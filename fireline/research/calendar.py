"""Daily recorded-event probability on the ten original Oregon circles only."""

import json
from pathlib import Path
import pandas as pd, numpy as np
from scipy.special import expit
from fireline.refinement.ignition import CENTERS, HOLD
from fireline.selection.occurrence import applicability


def design(d, sites, weather=True):
    s, c = d["sin"].to_numpy(), d["cos"].to_numpy()
    x = [s, c, 2 * s * c, c * c - s * s, d.weekend.to_numpy()]
    if weather:
        x.extend(
            [
                d.T2M_MAX,
                d.RH2M,
                d.WS10M,
                np.log1p(d.PRECTOTCORR),
                d.heat7,
                d.rh7,
                np.log1p(d.rain7),
                np.log1p(d.rain30),
            ]
        )
    for site in sites:
        indicator = d.site.eq(site).to_numpy(float)
        x.extend([indicator, indicator * s, indicator * c])
    data = np.column_stack(x).astype(float)
    if not np.isfinite(data).all():
        raise ValueError("Invalid predictors")
    return data


def probability(d, cfg):
    return expit(design(d, cfg["sites"], cfg["weather"]) @ cfg["beta"] + cfg["intercept"])


def record(site, day, w, root="artifacts/models"):
    day = pd.Timestamp(day)
    if site not in CENTERS or day.tzinfo is not None or day.year < 2020 or day != day.normalize():
        raise ValueError("Unknown circle or invalid date")
    if not w.index.equals(pd.date_range(end=day - pd.Timedelta(days=2), periods=30)):
        raise ValueError("Require 30 daily rows ending D-2")
    w = w[["T2M_MAX", "RH2M", "PRECTOTCORR", "WS10M"]]
    if (
        not np.isfinite(w).all().all()
        or (w == -999).any().any()
        or not w.RH2M.between(0, 100).all()
        or (w[["WS10M", "PRECTOTCORR"]] < 0).any().any()
    ):
        raise ValueError("Invalid weather")
    row = w.iloc[-1].to_dict()
    row.update(
        heat7=w.T2M_MAX.tail(7).mean(),
        rh7=w.RH2M.tail(7).mean(),
        rain7=w.PRECTOTCORR.tail(7).sum(),
        rain30=w.PRECTOTCORR.sum(),
        site=site,
        weekend=int(day.weekday() >= 5),
        sin=np.sin(day.dayofyear * 2 * np.pi / 365.25),
        cos=np.cos(day.dayofyear * 2 * np.pi / 365.25),
    )
    cfg = json.loads((Path(root) / "phase52_v4/calendar.json").read_text())
    p = probability(pd.DataFrame([row]), cfg)[0]
    outside = [k for k, (lo, hi) in cfg["ranges"].items() if not lo <= row[k] <= hi]
    return dict(
        model_version="phase52_v4",
        model_id="odf_site_season",
        data_origin="model_generated",
        target="odf_recorded_estimated_start",
        center_lat_lon=CENTERS[site],
        radius_km=40,
        site=site,
        day=str(day.date()),
        last_weather=str(w.index[-1].date()),
        recorded_start_probability=float(p),
        ignition_probability=None,
        applicability="extrapolation" if outside else "known_study_circle",
        outside_training_range=outside,
        uncertainty="Reporting effort and exact location error unknown. Local history required.",
    )
