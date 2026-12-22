"""Translate issue data once. Raster row zero is north, GeoJSON is lon/lat."""

import json
from datetime import timedelta
import numpy as np
import pandas as pd
from affine import Affine
from pyproj import Transformer
from rasterio.features import shapes
from shapely.geometry import shape, mapping
from shapely.ops import transform
from fireline.react.benchmark import grid_north_offset
from fireline.react.environment import SimulationScenario, WeatherState
from fireline.react.fuel_models import build_fuel_arrays
from fireline.research.spread import context
from fireline.contain.navigation import Terrain
from .contracts import Environment, guard, require, instant, utc

TO_WGS = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True)
WX = (
    "wind_speed_ms",
    "wind_dir_from_deg",
    "dead_fm_1h_pct",
    "dead_fm_10h_pct",
    "dead_fm_100h_pct",
    "live_herb_fm_pct",
    "live_woody_fm_pct",
)


def array(v):
    return np.asarray(v, dtype=np.float32)


def layer(a):
    return np.where(np.isfinite(a), a, None).tolist()


def plain(obj):
    return json.loads(json.dumps(obj, allow_nan=False, default=lambda x: x.item()))


def collection(features):
    return dict(
        type="FeatureCollection", crs_standard="EPSG:4326", source_crs="EPSG:5070", features=features
    )


def feature(kind, coords, **props):
    return dict(type="Feature", geometry=dict(type=kind, coordinates=coords), properties=props, id=None)


def weather(w, rotation):
    values = [array(getattr(w, k)) for k in WX]
    values[1] = (values[1] + rotation) % 360
    return WeatherState(
        *values, temperature_c=array(w.temperature_c) if w.temperature_c is not None else None
    )


class Scene:
    def __init__(self, env):
        if isinstance(env, dict):
            require(
                env.get("year") != 2024 and env.get("split") not in ("test", "holdout"),
                "Locked split.",
                "split",
                "LOCKED_HOLDOUT",
                403,
            )
        e = Environment.model_validate(env).model_copy(deep=True)
        guard(e.scenario_id)
        guard(e.incident_id)
        self.id = e.scenario_id
        self.synthetic = e.data_origin != "historical_observation"
        require(self.synthetic == (e.split == "mock"), "Source and split disagree.")
        self.issue = instant(e.forecast_issue_time_utc)
        require(e.year == self.issue.year, "Issue year mismatch.")
        s = e.spatial
        left, bottom, right, top = s.bounds
        require(
            s.transform == [100, 0, left, 0, -100, top] and right - left == 6400 and top - bottom == 6400,
            "Expected aligned 6.4 km north-up bounds.",
            "spatial",
        )
        self.affine = Affine(*s.transform)
        corners = TO_WGS.transform_bounds(*s.bounds, errcheck=True)
        require(
            -135 < corners[0] < corners[2] < -55 and 17 < corners[1] < corners[3] < 55,
            "Expected CONUS bounds.",
            "spatial",
        )
        self.rotation = grid_north_offset(s.bounds, s.crs)
        self.spatial = {
            **s.model_dump(),
            "bounds_wgs84": list(corners),
            "grid_north_offset_deg": self.rotation,
        }
        times = [instant(w.timestamp_utc) for w in e.weather_sequence]
        j = e.weather_issue_index
        require(
            times == sorted(set(times))
            and j < len(times)
            and times[j] <= self.issue < times[j] + timedelta(hours=1)
            and (j + 1 == len(times) or times[j + 1] > self.issue),
            "Need latest weather at or before issue, less than one hour old.",
            "weather_issue_index",
        )
        self.w = e.weather_sequence[j]
        require(
            self.w.temporal_origin != "forecast", "Use the separate hourly forecast input for predictions."
        )
        self.wx = weather(self.w, self.rotation)
        valid = np.array(e.valid_domain_mask)
        require(valid.any(), "No valid terrain.")
        if self.w.valid_mask is not None:
            require(
                np.array(self.w.valid_mask)[valid].all(), "Missing weather on valid terrain.", "valid_mask"
            )
        elevation, slope, fuel = map(array, [e.elevation_m, e.slope_deg, e.fuel_model_40])
        require(
            all(np.isfinite(a[valid]).all() for a in [elevation, slope, fuel]),
            "Missing required terrain values.",
        )
        fuel = np.nan_to_num(fuel, nan=99)
        _, burnable, unknown = build_fuel_arrays(fuel, valid_mask=valid)
        require(not unknown, "Unmapped fuel on valid terrain.", "fuel_model_40")
        self.seed = (
            np.zeros((64, 64), bool) if e.initial_fire_mask is None else np.array(e.initial_fire_mask)
        )
        require(not (self.seed & ~valid).any(), "Fire outside the valid grid.", "initial_fire_mask")
        canopy = array(e.canopy_cover_pct) if e.canopy_cover_pct is not None else None
        self.sc = SimulationScenario(
            np.nan_to_num(elevation),
            np.nan_to_num(slope),
            array(e.aspect_deg),
            fuel,
            self.seed,
            valid,
            None if canopy is None else np.nan_to_num(canopy),
        )
        self.frp = None if e.initial_frp_w_m2 is None else array(e.initial_frp_w_m2)
        if self.frp is not None:
            require(np.isfinite(self.frp[valid]).all(), "Partial FRP field.", "initial_frp_w_m2")
            self.frp = np.nan_to_num(self.frp)
        self.extra = None
        if e.context:
            c = e.context
            hist = pd.DataFrame(
                {"temperature_c": c.temperature_c, "dewpoint_c": c.dewpoint_c},
                index=pd.DatetimeIndex([instant(t) for t in c.timestamps]),
            )
            self.extra = context(
                self.issue, self.xy(31.5, 31.5)[0], np.array(c.detections), np.array(c.line), hist
            )
        roads = array(e.roads_mask) > 0 if e.roads_mask is not None else np.zeros_like(valid)
        water = np.array(e.water_sources_mask) if e.water_sources_mask is not None else fuel == 98
        blocked = np.zeros_like(valid) if e.blocked_mask is None else np.array(e.blocked_mask)
        assets = np.zeros_like(slope) if e.asset_weights is None else array(e.asset_weights)
        self.terrain = Terrain(slope, valid, roads, water, blocked, assets)
        self.data = e
        self.burnable = burnable

    def export(self):
        # Drop future observations and all final-outcome metadata, even from legacy mocks.
        return {
            **self.data.model_dump(
                exclude={"weather_sequence", "domain_integrity", "water_sources_geojson"}
            ),
            "forecast_issue_time_utc": utc(self.issue),
            "weather_issue_index": 0,
            "weather_sequence": [self.w.model_dump()],
            "spatial": self.spatial.copy(),
            "burnable_mask": self.burnable.tolist(),
            "domain_integrity": None,
            "water_sources_geojson": self.polygons(self.terrain.water, "water", self.data.data_origin),
        }

    def xy(self, row, col):
        return list(TO_WGS.transform(*(self.affine * (col + 0.5, row + 0.5)), errcheck=True))

    def polygons(self, mask, name, origin, **meta):
        features = []
        for geom, _ in shapes(mask.astype("uint8"), mask=mask, transform=self.affine):
            obj = transform(TO_WGS.transform, shape(geom))
            features.append(
                dict(
                    type="Feature",
                    id=None,
                    geometry=mapping(obj),
                    properties=dict(layer=name, data_origin=origin, **meta),
                )
            )
        return plain(collection(features))

    def match(self, t):
        if t is not None:
            require(instant(t) == self.issue, "Request must match scenario issue.", "issue_time_utc")


def development_input(sample, scenario_id):
    """Convert a trusted first-issue PyroStack development sample. No path resolution."""
    from fireline.predictive.forecast import from_canonical

    m = sample.metadata
    guard(m.incident_id)
    require(
        m.year in (2019, 2023) and m.split not in ("test", "holdout") and m.source_dataset == "PyroStack",
        "Expected an unlocked PyroStack development sample.",
        "year",
        "LOCKED_HOLDOUT",
        403,
    )
    t = pd.Timestamp(m.fire_timestamps_utc[0])
    sc, wx, frp = from_canonical(sample, t)
    times = pd.DatetimeIndex(m.weather_timestamps_utc)
    j = times.get_loc(t)
    require(
        j >= 24 and times[j - 24 : j + 1].equals(pd.date_range(end=t, periods=25, freq="h")),
        "Need previous 24 h for rain.",
    )

    def band(name):
        k = m.weather_channels.index(name)
        v = sample.weather_data[j - 24 : j + 1, k]
        require(
            sample.weather_valid_mask[j - 24 : j + 1, k].all() and np.isfinite(v).all(),
            "Incomplete weather.",
            name,
        )
        return v.astype(float)

    rain = band("precip_cum_daily_mm")
    increments = np.diff(rain, axis=0)
    reset = times[j - 23 : j + 1].hour == 1
    increments[reset] = rain[1:][reset]
    require(increments.min() >= -1e-5, "Unexpected precipitation reset.")
    direction = "wind_dir_from_deg" if "wind_dir_from_deg" in m.weather_channels else "wind_dir_deg"
    w = {k: getattr(wx, k).tolist() for k in WX}
    w.update(
        wind_dir_from_deg=band(direction)[-1].tolist(),
        temperature_c=band("temperature_c")[-1].tolist(),
        precipitation_24h_mm=increments.clip(min=0).sum(0).tolist(),
        timestamp_utc=utc(t),
    )
    return dict(
        scenario_id=scenario_id,
        incident_id=m.incident_id,
        source_dataset=m.source_dataset,
        data_origin="historical_observation",
        year=m.year,
        region=m.region,
        split="train" if m.year == 2019 else "val",
        forecast_issue_time_utc=utc(t),
        spatial=m.spatial.model_dump(mode="json"),
        weather_sequence=[w],
        elevation_m=layer(sc.elevation_m),
        slope_deg=layer(sc.slope_deg),
        aspect_deg=layer(sc.aspect_deg),
        fuel_model_40=sc.fuel_code_40.astype(int).tolist(),
        canopy_cover_pct=layer(sc.canopy_cover_pct),
        initial_fire_mask=sc.initial_fire_mask.tolist(),
        initial_frp_w_m2=frp.tolist(),
        valid_domain_mask=sc.operational_valid_mask.tolist(),
        notes=[
            "PyroStack v1 by Kondur et al. CC BY 4.0 https://zenodo.org/records/20434804",
            "Derived issue fields. Daily precipitation reset at 01 UTC. Frozen canonical missing-value conventions.",
            "Roads and asset weights unavailable. Agent staging and intervention resources are simulated.",
        ],
    )
