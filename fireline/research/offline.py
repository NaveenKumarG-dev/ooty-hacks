"""Versioned research inference with v1-compatible scenario metadata."""

from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from fireline.selection.offline import react_v1
from .spread import Spread, NAMES


def forecast(template, sc, wx, frp, *, root="artifacts/models", name="native", rule="rank", extra=None):
    """Use only with matching first-observation metadata. Latency excludes model loading."""
    if name not in NAMES:
        raise ValueError("Unknown network")
    fallback = name == "context" and (extra is None or not np.isfinite(extra).all())
    if fallback:
        name = "native"
    net = Spread(Path(root) / "phase52_v4", name, rule)
    start = perf_counter()
    pred, cuts = net.run(sc, wx, frp, template["horizons"][-1]["horizon_hours"], extra=extra)
    elapsed = 1000 * (perf_counter() - start)
    # Delegate footprint and horizon checks and all shared fields to the v1 serializer.
    shared = SimpleNamespace(cfg={"threshold": cuts[0][0]})
    result = react_v1(template, pred, shared, elapsed)
    result["model_version"] = "phase52_v4"
    if fallback:
        result["notes"].append("Missing observed context. Used native network and its calibration.")
    for row, (pixel, gate) in zip(result["horizons"], cuts, strict=True):
        row.update(
            spatial_probability_threshold=pixel,
            growth_gate_threshold=gate,
            growth_gate_open=row["growth_probability"] >= gate,
        )
    return result
