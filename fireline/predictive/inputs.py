"""Issue-only features shared by training and offline use."""

import numpy as np
from scipy.ndimage import distance_transform_edt, binary_erosion, uniform_filter
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
from fireline.react.models import IsotropicCAModel, AnisotropicCAModel, RothermelTravelTimeModel
from fireline.react.rothermel import RothermelParams

HOURS = (12, 24, 36, 48)
WX_KEYS = ("ws", "wd", "m1", "m10", "m100", "lh", "lw")
DIRECT = (
    "initial",
    "distance",
    "density",
    "slope",
    "up_e",
    "up_n",
    "elevation",
    "canopy",
    "grass",
    "shrub",
    "timber",
    "burnable",
    "east",
    "north",
    "downwind",
    "m1",
    "m10",
    "m100",
    "herb",
    "woody",
    "hour",
    "area",
    "frp",
)
CHANNELS = DIRECT + ("iso", "aniso", "roth", "eta_aniso", "eta_roth")


def engines(params):
    ca = params["aniso"]
    r = params["grouped"]
    return (
        IsotropicCAModel(params["iso"]["rate"]),
        AnisotropicCAModel(ca["rate"], ca["wind"]),
        RothermelTravelTimeModel(
            RothermelParams(
                ros_scale=r["rate"],
                waf_scale=r["waf"],
                grass_scale=r["grass"],
                woody_scale=r["woody"],
                use_canopy_waf=True,
            )
        ),
    )


def simulate(sc, weather, params, hours=48):
    """An independent episode per model. Weather is either a single issue field or hourly replay."""
    if hours not in HOURS or len(weather) not in (1, hours):
        raise ValueError("Require issue weather or a complete hourly series")
    arrivals = []
    for model in engines(params):
        env = WildfireSimEnv(sc, model)
        for i in range(6 * hours):
            env.step(weather[0 if len(weather) == 1 else i // 6])
        arrivals.append(env.arrival_time_min)
    return np.stack(arrivals)


def features(sc, wx, frp, arrivals, hours):
    """No future observations. Clip arrival channels independently at each forecast horizon."""
    if hours not in HOURS or not sc.initial_fire_mask.any():
        raise ValueError("Expected a supported horizon and an observed seed")
    init = sc.initial_fire_mask.astype(bool)
    dist, idx = distance_transform_edt(~init, return_indices=True)
    dr, dc = np.indices(init.shape) - idx
    direction = np.deg2rad(wx.wind_dir_from_deg)
    east, north = -np.sin(direction), -np.cos(direction)
    aspect = np.deg2rad(sc.aspect_deg)
    slope = sc.slope_deg / 45
    fuel = sc.fuel_code_40
    cc = sc.canopy_cover_pct if sc.canopy_cover_pct is not None else np.zeros_like(slope)
    terrain = np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    if sc.operational_valid_mask is not None:
        terrain &= sc.operational_valid_mask
    up = np.where(np.isfinite(aspect) & (aspect >= 0), slope, 0)
    t = 60 * hours
    masks = arrivals <= t
    aa = np.maximum(0, 1 - arrivals[1:] / t)
    stack = np.stack(
        [
            init,
            np.minimum(dist / 20, 2),
            uniform_filter(init.astype(float), 9, mode="constant"),
            slope,
            -np.sin(aspect) * up,
            -np.cos(aspect) * up,
            sc.elevation_m / 2500,
            cc / 100,
            (fuel >= 101) & (fuel <= 124),
            (fuel >= 141) & (fuel <= 149),
            (fuel >= 161) & (fuel <= 189),
            np.isin(
                fuel,
                [
                    *range(101, 110),
                    *range(121, 125),
                    *range(141, 150),
                    *range(161, 166),
                    *range(181, 190),
                    *range(201, 205),
                ],
            )
            & terrain,
            east * wx.wind_speed_ms / 8,
            north * wx.wind_speed_ms / 8,
            (dc * east - dr * north) / np.maximum(dist, 1) * wx.wind_speed_ms / 8,
            wx.dead_fm_1h_pct / 20,
            wx.dead_fm_10h_pct / 20,
            wx.dead_fm_100h_pct / 20,
            wx.live_herb_fm_pct / 150,
            wx.live_woody_fm_pct / 150,
            np.full(init.shape, hours / 48),
            np.full(init.shape, np.log1p(init.sum()) / 8),
            np.log1p(np.maximum(frp, 0)) / 6,
            *masks,
            *aa,
        ]
    )
    return np.nan_to_num(stack.astype(np.float32), posinf=0, neginf=0)


def summaries(x):
    """Regional features computed from issue fields and simulated expansion."""
    d = dict(zip(CHANNELS, x, strict=True))
    init = d["initial"] > 0
    band = d["distance"] <= 0.25
    out = dict(
        hours=d["hour"][0, 0],
        area=d["area"][0, 0],
        perimeter=np.log1p((init & ~binary_erosion(init)).sum()),
        clusters_density=d["density"][init].mean(),
        frp_max=d["frp"].max(),
        frp_mean=d["frp"][init].mean(),
        relief=d["elevation"][band].std(),
        speed=np.hypot(d["east"], d["north"])[band].mean(),
    )
    for k in (
        "slope",
        "elevation",
        "canopy",
        "grass",
        "shrub",
        "timber",
        "burnable",
        "m1",
        "m10",
        "m100",
        "herb",
        "woody",
    ):
        out[k] = d[k][band].mean()
    for k in ("iso", "aniso", "roth"):
        out[k] = np.log1p((d[k] * (~init)).sum())
    return out


def prior_logit(x):
    # Explicit bounded offset. Residual networks learn corrections to this soft physics vote.
    return (
        -3.5
        + 1.1 * x[..., len(DIRECT), :, :]
        + 1.3 * x[..., len(DIRECT) + 1, :, :]
        + 1.1 * x[..., len(DIRECT) + 2, :, :]
    )


def overlap(starts, step, origin):
    """Fraction of each native interval covered by individual 100 m cells."""
    edges = origin + 100 * np.arange(65)
    lo = np.maximum(starts[:, None], edges[:-1])
    hi = np.minimum(starts[:, None] + step, edges[1:])
    a = np.maximum(0, hi - lo) / step
    keep = np.flatnonzero(np.isclose(a.sum(1), 1))
    if not len(keep):
        raise ValueError("Empty native interior")
    return keep, a[keep]


def project(mask, wy, wx):
    return wy @ mask.astype(float) @ wx.T
