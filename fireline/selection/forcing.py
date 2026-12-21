"""Issue-safe forecast adapter. Reanalysis replay lives only in the benchmark."""

from dataclasses import dataclass, fields
import numpy as np
import pandas as pd
from fireline.predictive.inputs import HOURS, features, simulate
from fireline.react.environment import WeatherState
from dataclasses import replace


def aware(t):
    a = pd.Timestamp(t)
    if pd.isna(a) or a.tzinfo is None:
        raise ValueError("Need a timezone-aware timestamp")
    return a.tz_convert("UTC")


@dataclass(frozen=True)
class Sequence:
    initialized: str
    available: str
    valid: tuple
    states: tuple
    source: str
    kind: str = "forecast"

    def hourly(self, issue, hours):
        start = aware(issue)
        if (
            self.kind != "forecast"
            or not self.source
            or not aware(self.initialized) <= aware(self.available) <= start
        ):
            raise ValueError("Forecast not available at issue")
        if (
            hours not in HOURS
            or tuple(map(aware, self.valid)) != tuple(pd.date_range(start, periods=hours, freq="h"))
            or len(self.states) != hours
        ):
            raise ValueError("Need one ordered state per forecast hour")
        for w in self.states:
            if not isinstance(w, WeatherState):
                raise ValueError("Invalid weather state")
            for k in fields(w):
                v = getattr(w, k.name)
                if k.name == "temperature_c" and v is None:
                    continue
                if (
                    np.shape(v) != (64, 64)
                    or not np.isfinite(v).all()
                    or (k.name != "temperature_c" and np.min(v) < 0)
                ):
                    raise ValueError("Invalid forecast field")
            if np.max(w.wind_dir_from_deg) >= 360:
                raise ValueError("Invalid wind direction")
        return self.states


def forecast(model, sc, wx, frp, sequence, issue, hours=12):
    if sc.initial_fire_mask.shape != (64, 64) or sc.resolution_m != 100 or sc.time_step_min != 10:
        raise ValueError("Invalid scenario")
    series = sequence.hourly(issue, hours)
    a = simulate(sc, series, model.config["physics"], hours)
    x = np.stack([features(sc, wx, frp, a, h) for h in HOURS if h <= hours])
    return replace(model.result(x, model.probabilities(x)), weather_mode="supplied_hourly_forecast")
