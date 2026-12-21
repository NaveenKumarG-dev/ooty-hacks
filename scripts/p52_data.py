"""Development-only data. All acquisitions terminate at the first fire observation."""

import json
from pathlib import Path
from collections import namedtuple
import numpy as np, pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.model_selection import GroupKFold
from pyproj import Transformer
from fireline.research.spread import context, channels, ROOT
from scripts.p5_physics import V1

OUT = Path("reports/phase_5_2")
CACHE = Path("artifacts/benchmarks/phase52_v4")
Data = namedtuple("Data", "df x y v native")


def distances(d):
    # Euclidean separation of two map-aligned square windows, in meters.
    a = d[["left", "top"]].to_numpy(float)
    return np.linalg.norm(np.maximum(0, abs(a[:, None, :] - a[None, :, :]) - 6400), axis=-1)


def groups(d):
    near = distances(d) < 10000
    ids = d.event_id.to_numpy()
    return connected_components(near | (ids[:, None] == ids[None, :]), directed=False)[1]


def manifest(train):
    d = pd.read_csv("reports/phase_3/samples.csv").query("cohort=='wildfire_only'").reset_index(drop=True)
    year = 2019 if train else 2023
    d = d[d.year == year].reset_index(drop=True)
    if not (d.event_id.str[-8:-4] == str(year)).all() or not d.split.eq("train" if train else "val").all():
        raise ValueError("Forbidden split")
    if train:
        d["fold"] = -1
        for i, (_, test) in enumerate(GroupKFold(3).split(d, groups=groups(d))):
            d.loc[test, "fold"] = i
    return d


def separation():
    a, b = [manifest(train).query("h==12").copy() for train in [True, False]]
    d = pd.concat([a, b], ignore_index=True)
    b["distance_m"] = distances(d)[len(a) :, : len(a)].min(axis=1)
    b["nearest_m"] = b.groupby("event_id").distance_m.transform("min")
    b["cluster"] = groups(b)
    return b[["event_id", "tile", "region", "nearest_m", "cluster"]]


def path_for(tile, year):
    eid = tile.split("_")[0]
    if (
        year not in (2019, 2023)
        or eid[-8:-4] != str(year)
        or not eid.isalnum()
        or tile not in (eid + "_0", eid + "_1")
    ):
        raise ValueError("Development tiles only")
    name = f"pyrostack_{eid}_g64x64_100m.npz"
    p = V1 / "windows" / tile / name
    if not p.exists() and tile.endswith("_0"):
        p = Path("artifacts/processed/compact_conus/historical") / name
    return p


def additional(row):
    p = path_for(row.tile, row.year)
    m = json.loads(p.with_suffix(".json").read_text())
    if (
        m["incident_id"] != row.event_id
        or int(m["year"]) != row.year
        or pd.Timestamp(m["fire_timestamps_utc"][0]) != pd.Timestamp(row.issue)
    ):
        raise ValueError("Mismatched event or issue")
    sp = m["spatial"]
    left, bottom, right, top = sp["bounds"]
    if sp["crs"] != "EPSG:5070" or left != row.left or top != row.top:
        raise ValueError("Unexpected CRS or tile")
    lon, _ = Transformer.from_crs(sp["crs"], "EPSG:4326", always_xy=True).transform(
        (left + right) / 2, (top + bottom) / 2
    )
    t = pd.Timestamp(row.issue)
    wt = pd.to_datetime(m["weather_timestamps_utc"], utc=True)
    if not wt.is_monotonic_increasing or not wt.is_unique:
        raise ValueError("Weather dates")
    j = wt.get_loc(t)
    if j < 6:
        raise ValueError("Insufficient past weather")
    with np.load(p) as src:
        fire = src["fire_data"][0]
        ok = src["fire_valid_mask"][0]
        masks = []
        for k in ["new_fire_pixels", "fire_line"]:
            i = m["fire_channels"].index(k)
            masks.append((fire[i] > 0) & ok[i])
        ix = [m["lr_weather_channels"].index(k) for k in ["temperature_c", "dewpoint_c"]]
        a = src["lr_weather_data"][j - 6 : j + 1, ix].astype(float)
        v = src["lr_weather_valid_mask"][j - 6 : j + 1, ix]
        count = v.sum((2, 3))
        if not count[[0, -1]].all():
            if row.year != 2023:
                raise ValueError("Incomplete training context")
            return np.full((6, 64, 64), np.nan, np.float32)
        hourly = np.where(v, a, 0).sum((2, 3)) / np.maximum(count, 1)
    return context(
        t,
        lon,
        *masks,
        pd.DataFrame(hourly, index=wt[j - 6 : j + 1], columns=["temperature_c", "dewpoint_c"]),
    )


def load(train):
    df = manifest(train)
    xs = []
    ys = []
    vs = []
    n = []
    for tile, g in df.groupby("tile", sort=False):
        row = next(g.itertuples())
        extra = additional(row)
        with np.load(V1 / (tile + ".npz")) as z:
            x, y, v, b, m, wy, wx = [z[k] for k in ["x", "area", "mask", "truth", "valid", "wy", "wx"]]
        sl = slice(g.index[0], g.index[-1] + 1)
        assert len(x) == len(g) == sl.stop - sl.start and list(g.h) == list(range(12, len(x) * 12 + 1, 12))
        assert (x[:, 0] == y[0]).all()
        np.testing.assert_array_equal(g.growth.to_numpy(), (b[1:] & ~b[0] & m[1:] & m[0]).sum((1, 2)))
        xs.append(channels(x, extra))
        ys.append(y[1:])
        vs.append(v[0] & v[1:] & ~y[0])
        n.append((sl, b, m, wy, wx))
    return Data(df, np.concatenate(xs), np.concatenate(ys), np.concatenate(vs), n)


def pack(data):
    """Padded native row/column overlap matrices. Padding has zero loss weight."""
    count = len(data.df)
    wy = np.zeros((count, 22, 64), np.float32)
    wx = np.zeros_like(wy)
    target = np.zeros((count, 22, 22), bool)
    free = np.zeros_like(target)
    for sl, b, m, ry, rx in data.native:
        h, w = b.shape[1:]
        wy[sl, :h] = ry
        wx[sl, :w] = rx
        target[sl, :h, :w] = b[1:]
        free[sl, :h, :w] = m[1:] & m[0] & ~b[0]
    return wy, wx, target, free
