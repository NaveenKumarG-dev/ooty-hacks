"""Applicability of circle-day ODF estimates. No cell allocation."""

from scipy.special import expit, logit
from fireline.refinement.ignition import HOLD, CENTERS
import numpy as np


def adjust(score, offset):
    return expit(logit(np.clip(score, 1e-8, 1 - 1e-8)) + offset)


def applicability(site, fields, spec):
    if site not in CENTERS:
        raise ValueError("Outside study circles")
    if any(not np.isfinite(fields[k]) for k in spec["ranges"]):
        raise ValueError("Incomplete predictor record")
    outside = [k for k, (lo, hi) in spec["ranges"].items() if not lo <= fields[k] <= hi]
    return dict(
        geographic_transfer=site in HOLD,
        outside_training_range=outside,
        applicability="extrapolation" if site in HOLD or outside else "study_circle_only",
        uncertainty="Unknown reporting coverage and location error. Calibration varies by site.",
        ignition_probability=None,
    )


def local_recorded_start(site, day, weather, root="artifacts/models"):
    """Known-site experiment. Use only with a local-day weather history ending two days before D."""
    import pandas as pd
    import json
    from pathlib import Path
    from fireline.refinement.ignition import recorded_start

    root = Path(root)
    base = recorded_start(site, day, weather, root=root / "phase5_v2")
    day = pd.Timestamp(day)
    if day.year < 2020:
        raise ValueError("Before calibration cutoff")
    spec = json.loads((root / "phase51_v3/sites.json").read_text())
    row = weather.iloc[-1].to_dict()
    row.update(
        sin=np.sin(day.dayofyear * 2 * np.pi / 365.25),
        cos=np.cos(day.dayofyear * 2 * np.pi / 365.25),
        weekend=int(day.weekday() >= 5),
        rain7=weather.PRECTOTCORR.tail(7).sum(),
        rain30=weather.PRECTOTCORR.sum(),
        heat7=weather.T2M_MAX.tail(7).mean(),
        rh7=weather.RH2M.tail(7).mean(),
    )
    base.update(applicability(site, row, spec))
    base.update(
        model_version="phase51_v3",
        model_id="odf_local",
        recorded_start_probability=float(adjust(base["recorded_start_probability"], spec["offset"][site])),
    )
    return base
