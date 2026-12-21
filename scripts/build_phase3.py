"""Versioned native evaluation grids and issue-only REACT training tensors."""

from pathlib import Path
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor
import time, json, re
import numpy as np
import pandas as pd
from scipy.ndimage import label
import fireline.data
import rasterio
from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.feature_registry import FeatureRegistry
from fireline.data.compact_storage import save_compact_sample
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState
from fireline.predictive.inputs import WX_KEYS, simulate, features, overlap, project

DATA = Path("artifacts/processed/phase3_v1")
OUT = Path("reports/phase_3")
CAL = json.loads(Path("reports/phase_2_1/calibration.json").read_text())


def validate(row):
    eid = row["event_id"]
    if (
        not re.fullmatch(r"[A-Z]{2}\d+(2019|2023)\d{4}", eid)
        or str(row["year"]) != eid[-8:-4]
        or (row["year"], row["split"], row["cohort"])
        not in [
            (2019, "train", "wildfire_only"),
            (2023, "val", "wildfire_only"),
            (2023, "val", "prescribed_only"),
        ]
    ):
        raise ValueError("Development cohort required")


def anchors(observed, xs, ys, bounds):
    """Keep occupied legacy tile, then cover every missed eight-connected component."""
    ids, n = label(observed, np.ones((3, 3)))
    rr, cc = np.where(observed)
    left, bottom, right, top = bounds
    hit = (xs >= left) & (xs < right) & (ys > bottom) & (ys <= top)
    selected = [None] if hit.any() else []
    missed = set(range(1, n + 1)) - set(ids[rr[hit], cc[hit]])
    for i in sorted(missed):
        r, c = np.where(ids == i)
        j = np.argmin((r - r.mean()) ** 2 + (c - c.mean()) ** 2)
        selected.append((int(r[j]), int(c[j])))
    if not selected:
        raise ValueError("No initial observation")
    return selected


def process(row):
    validate(row)
    eid = row["event_id"]
    src = Path(f"datasets/PyroStack/fires_{row['year']}/cubes/{eid}")
    path = Path(f"artifacts/processed/compact_conus/historical/pyrostack_{eid}_g64x64_100m.npz")
    if any(
        sha256(file.read_bytes()).hexdigest() != row[key]
        for file, key in [(path, "npz_sha256"), (path.with_suffix(".json"), "sidecar_sha256")]
    ):
        raise ValueError("Changed input")
    legacy = json.loads(path.with_suffix(".json").read_text())
    fold = int(sha256(eid.encode()).hexdigest(), 16) % 3 if row["split"] == "train" else -1
    params = CAL["fold_choices"][fold] if fold >= 0 else CAL["full_train"]
    count = min(4, len(legacy["fire_timestamps_utc"]) - 1)
    with rasterio.open(src / "fire_spread/farea.tif") as f:
        tr = f.transform
        if f.crs.to_epsg() != 5070 or (tr.a, tr.e, tr.b, tr.d) != (300, -300, 0, 0):
            raise ValueError("Expected north-up native FEDS grid")
        seed = f.read(1, masked=True).filled(0) > 0
        xs, ys = f.xy(*np.where(seed))
        selections = anchors(seed, xs, ys, legacy["spatial"]["bounds"])
        raw = f.read(range(1, count + 2), masked=True)
    records = []
    for j, anchor in enumerate(selections):
        tile = f"{eid}_{j}"
        pair = (path, path.with_suffix(".json"))
        if anchor is not None:
            cfg = AdapterConfig.load(Path("configs/adapters/pyrostack.yaml"))
            reg = FeatureRegistry.load()
            sample = PyroStackAdapter(cfg, reg).load_sample(
                source=src,
                year=row["year"],
                region="CONUS",
                initial_pixel=anchor,
                max_weather_steps=110,
                max_fire_steps=count + 1,
            )
            pair = save_compact_sample(sample, src, cfg, reg, DATA / "windows" / tile)
        meta = json.loads(pair[1].read_text())
        left, bottom, right, top = meta["spatial"]["bounds"]
        iy, wy = overlap(-tr.f + 300 * np.arange(raw.shape[1]), 300, -top)
        ix, wx = overlap(tr.c + 300 * np.arange(raw.shape[2]), 300, left)
        native = raw[:, iy][:, :, ix]
        truth = native.filled(0) > 0
        valid = ~np.ma.getmaskarray(native)
        inc = _load_incident_for_sim(*pair)
        ft = inc["fire_ts"]
        start = weather_index(inc["wx_ts"], ft[0])
        hours = count * 12
        if not (ft.diff()[1:] == pd.Timedelta(hours=12)).all() or not inc["wx_ts"][
            start : start + hours
        ].equals(pd.date_range(ft[0], periods=hours, freq="h").as_unit(inc["wx_ts"].unit)):
            raise ValueError("Unsupported time grid")
        weather = [
            WeatherState(*(inc["wx_stack"][k][i] for k in WX_KEYS)) for i in range(start, start + hours)
        ]
        sc = inc["scenario"]
        if not sc.initial_fire_mask.any():
            raise ValueError("Empty window")
        with np.load(pair[0]) as d:
            frp = np.nan_to_num(d["fire_data"][0, meta["fire_channels"].index("frp_w_m2")])
        t = time.perf_counter()
        arrival = simulate(sc, weather[:1], params, hours)
        elapsed = time.perf_counter() - t
        replay = simulate(sc, weather, params, hours) if fold < 0 else None
        x = []
        for k in range(1, count + 1):
            h = 12 * k
            target = truth[k] & ~truth[0] & valid[k] & valid[0]
            x.append(features(sc, weather[0], frp, arrival, h))
            records.append(
                dict(
                    event_id=eid,
                    year=row["year"],
                    split=row["split"],
                    cohort=row["cohort"],
                    region=row["region"],
                    tile=tile,
                    fold=fold,
                    h=h,
                    issue=str(ft[0]),
                    weather=str(inc["wx_ts"][start]),
                    target=str(ft[k]),
                    anchor=str(anchor),
                    left=left,
                    top=top,
                    native_left=tr.c + ix[0] * 300,
                    native_top=tr.f - iy[0] * 300,
                    native_height=len(iy),
                    native_width=len(ix),
                    initial=int(truth[0].sum()),
                    growth=int(target.sum()),
                    initial100=int(sc.initial_fire_mask.sum()),
                    growth100=int((inc["farea"][k] & ~sc.initial_fire_mask).sum()),
                    sim_s=elapsed,
                )
            )
        np.savez_compressed(
            DATA / f"{tile}.npz",
            x=np.stack(x),
            truth=truth,
            valid=valid,
            area=inc["farea"][: count + 1],
            mask=inc["eval_valid"][: count + 1],
            wy=wy,
            wx=wx,
            replay=replay if replay is not None else np.array([]),
        )
    return records


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    ledger = pd.read_csv("reports/phase_2_1/inputs.csv")
    regions = pd.read_csv(
        "reports/phase_1_1/split_assignments_v2.csv", usecols=["event_id", "macro_region"]
    )
    rows = (
        ledger.merge(regions, validate="one_to_one")
        .rename(columns={"macro_region": "region"})
        .to_dict("records")
    )
    if len(rows) != 437:
        raise ValueError("Incomplete development cohort")
    for row in rows:
        validate(row)
    t = time.perf_counter()
    result = []
    with ProcessPoolExecutor(4) as pool:
        for i, part in enumerate(pool.map(process, rows), 1):
            result.extend(part)
            if i % 25 == 0 or i == len(rows):
                print(i, len(result), round(time.perf_counter() - t, 2), flush=True)
    df = pd.DataFrame(result)
    df.to_csv(OUT / "samples.csv", index=False)
    print(df.groupby(["split", "cohort", "h"]).growth.agg(["size", lambda x: (x > 0).sum()]))
