"""Phase 5.1 offline selection and v1 wire adapter."""

import hashlib, json
from dataclasses import replace
from copy import deepcopy
from pathlib import Path
import numpy as np
from .forecast import Candidate, MODES, LATER
from .dispatch import Linked, Sequence
from fireline.refinement.spatial import predictor


def verify(root, manifest):
    root = Path(root)
    for name, digest in manifest["files"].items():
        file = (root / name).resolve()
        if (
            not file.is_relative_to(root.resolve())
            or hashlib.sha256(file.read_bytes()).hexdigest() != digest
        ):
            raise ValueError("Model integrity failure")
    return True


def load_model(version="phase3_v1", root="artifacts/models", mode=None):
    root = Path(root)
    if version == "phase51_v3" and mode in (*MODES, *LATER):
        return Candidate(mode, root / version, root / "phase3_v1")
    if version in ("phase3_v1", "phase5_v2") and mode is None:
        return predictor(version, root / version)
    raise ValueError("Unknown version or missing candidate head")


def dispatch(case, policy="both"):
    if policy not in ("both", "rolling", "top64", "linked", "sequence", "none"):
        raise ValueError("Unknown dispatch policy")
    sim = case.start("aniso", "none" if policy == "none" else "rolling")
    if policy in ("rolling", "none"):
        return sim
    if sim.pred is not None:
        # Disable the dispatch penalty alone. Preserve the published forecast uncertainty.
        sim.pred = replace(sim.pred, uncertainty=np.zeros_like(sim.pred.uncertainty))
    if policy == "top64":
        sim.cfg = replace(sim.cfg, top=64)
    if policy in ("linked", "sequence"):
        cls = Linked if policy == "linked" else Sequence
        sim = cls(
            sim.env,
            sim.map,
            list(sim.units.values()),
            sim.depot,
            sim.policy,
            sim.cfg,
            sim.pred,
            sim.prevent,
            False,
        )
    return sim


def react_v1(template, pred, model, elapsed_ms):
    """Re-use only matching scenario metadata. Rebuild all dynamic fields."""
    out = deepcopy(template)
    init = np.asarray(out["initial_fire_mask"], bool)
    if not np.array_equal(init, pred.cumulative_mask[0] & ~pred.new_burn_mask[0]):
        raise ValueError("Mismatched initial footprint")
    if tuple(h["horizon_hours"] for h in out["horizons"]) != pred.hours:
        raise ValueError("Mismatched horizons")
    if isinstance(model, Candidate):
        version = "phase51_v3"
        cuts = model.cfg["cuts"]
    elif hasattr(model, "cfg"):
        version = "phase5_v2"
        cuts = [(model.cfg["threshold"], 0)] * len(pred.hours)
    else:
        version = "phase3_v1"
        k = model.config["parameters"]
        cuts = [(k[model.spatial]["threshold"], k[model.event]["threshold"])] * len(pred.hours)
    out.update(
        model_version=version,
        model_id=pred.model,
        model_availability="available",
        data_origin="model_generated",
        weather_mode={
            "issue_persistence": "issue_persistence",
            "supplied_hourly_forecast": "hourly_series",
        }[pred.weather_mode],
        inference_latency_ms=elapsed_ms,
        physics_arrival_time_min=None,
        notes=["Thresholds apply to new proposals. Earlier additions persist."],
        limitations=[
            "Entropy measures pixel ambiguity only. No modeled suppression or operational guarantee."
        ],
    )
    for i, h in enumerate(out["horizons"]):
        threshold, gate = cuts[i]
        new, total, u = pred.new_burn_mask[i], pred.cumulative_mask[i], pred.uncertainty[i]
        h.update(
            growth_probability=float(pred.growth_probability[i]),
            growth_gate_threshold=gate,
            growth_gate_open=bool(pred.growth_probability[i] >= gate),
            spatial_probability_threshold=threshold,
            new_burn_probability=pred.new_burn_probability[i].tolist(),
            new_burn_mask=new.tolist(),
            cumulative_mask=total.tolist(),
            uncertainty_entropy_bits=u.tolist(),
            new_burned_cells=int(new.sum()),
            cumulative_burned_cells=int(total.sum()),
            new_burned_area_km2=float(new.sum() * 0.01),
            cumulative_burned_area_km2=float(total.sum() * 0.01),
            mean_uncertainty_bits=float(u.mean()),
            max_uncertainty_bits=float(u.max()),
            perimeter_geojson=None,
        )
    json.dumps(out, allow_nan=False)
    return out
