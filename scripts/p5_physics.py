"""Discrete train-only ROS scale sweep. Every score is made on original native cell support."""

from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ProcessPoolExecutor
import copy, json, time
import pandas as pd, numpy as np
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState
from fireline.predictive.inputs import simulate, project, WX_KEYS
from fireline.predictive.forecast import from_canonical
from fireline.evaluation.metrics import spread_direction_error_deg
from scripts.p5_expand import PyroStackAdapter, AdapterConfig, FeatureRegistry
from fireline.data.adapters.pyrostack import PyroStackAdapter

OUT = Path("reports/phase_5")
V1 = Path("artifacts/processed/phase3_v1")
CACHE = Path("artifacts/phase5/physics_v2")
PARAM = json.loads(Path("reports/phase_3/training.json").read_text())["config"]["physics"]
NAMES = ["iso", "aniso", "grouped"]


def load(tile):
    eid = tile.split("_")[0]
    year = eid[-8:-4]
    if year not in ("2019", "2023") or not eid.isalnum():
        raise ValueError(eid)
    p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{eid}_g64x64_100m.npz"
    if (V1 / "windows" / tile).exists():
        p = V1 / "windows" / tile / p.name
    elif not tile.endswith("_0"):
        raise ValueError(tile)
    inc = _load_incident_for_sim(p, p.with_suffix(".json"))
    j = weather_index(inc["wx_ts"], inc["fire_ts"][0])
    w = WeatherState(*(inc["wx_stack"][k][j] for k in WX_KEYS))
    return inc["scenario"], w, p


def score(row):
    tile = row.tile
    eid = row.event_id
    target = CACHE / (tile + ".csv")
    if target.exists():
        return pd.read_csv(target)
    if row.year == 2014:
        if eid[-8:-4] != "2014" or not eid.isalnum():
            raise ValueError(eid)
        raw = Path("artifacts/phase5/cubes") / eid
        sample = PyroStackAdapter(
            AdapterConfig.load(Path("configs/adapters/pyrostack.yaml")), FeatureRegistry.load()
        ).load_sample(source=raw, year=2014, region="CONUS", max_fire_steps=5, max_weather_steps=110)
        sc, w, _ = from_canonical(sample, sample.metadata.fire_timestamps_utc[0])
        folder = Path("artifacts/phase5/windows")
    else:
        sc, w, _ = load(tile)
        folder = V1
    with np.load(folder / (tile + ".npz")) as z:
        truth, valid, wx, wy = [z[k] for k in ("truth", "valid", "wx", "wy")]
        assert np.array_equal(sc.initial_fire_mask, z["area"][0])
    fuel = sc.fuel_code_40[sc.initial_fire_mask]
    fuel = fuel[(fuel >= 101) & (fuel <= 204)]
    code = np.unique(fuel, return_counts=True)
    mode = code[0][code[1].argmax()] if len(fuel) else 0
    group = "other" if mode == 0 else "grass" if mode < 140 else "shrub" if mode < 160 else "wood"
    results = []
    for scale in [0.65, 1.0, 1.4]:
        cfg = copy.deepcopy(PARAM)
        for n in NAMES:
            cfg[n]["rate"] *= scale
        arrivals = simulate(sc, [w], cfg, 12 * (len(truth) - 1))
        for engine, a in zip(NAMES, arrivals):
            for i in range(1, len(truth)):
                pred = (project(a <= i * 720, wy, wx) >= 0.5) | truth[0]
                ok = valid[i] & valid[0]
                free = ok & ~truth[0]
                obs = truth[i]
                yes = (obs & free).any()

                def iou(b):
                    return (pred & obs & b).sum() / max(1, ((pred | obs) & b).sum())

                results.append(
                    dict(
                        tile=tile,
                        event_id=eid,
                        year=row.year,
                        h=i * 12,
                        region=row.region,
                        fuel=group,
                        engine=engine,
                        scale=scale,
                        iou=iou(ok),
                        growth=iou(free) if yes else np.nan,
                        false_growth=np.nan if yes else float((pred & free).any()),
                        direction=spread_direction_error_deg(
                            truth[0] & ok, pred & ok, obs & ok, min_shift_cells=1 / 6
                        ),
                    )
                )
    d = pd.DataFrame(results)
    d.to_csv(target, index=False)
    return d


def agg(d, keys):
    return (
        d.groupby(keys + ["event_id"])[["iou", "growth", "false_growth", "direction"]]
        .mean()
        .groupby(keys)
        .mean()
    )


if __name__ == "__main__":
    start = time.time()
    CACHE.mkdir(exist_ok=True)
    v1 = pd.read_csv("reports/phase_3/samples.csv").query("cohort=='wildfire_only' and h==12")
    new = pd.read_csv(OUT / "expanded.csv")
    new = new[~new.event_id.duplicated(False)].copy()
    new["region"] = "added"
    rows = []
    with ProcessPoolExecutor(4) as pool:
        for cohort, frame in [
            ("train", pd.concat([v1[v1.year == 2019], new])),
            ("validation", v1[v1.year == 2023]),
        ]:
            jobs = [pool.submit(score, SimpleNamespace(**r)) for r in frame.to_dict("records")]
            parts = []
            for j, job in enumerate(jobs):
                parts.append(job.result())
                if j % 30 == 0:
                    print(cohort, j, round(time.time() - start), flush=True)
            df = pd.concat(parts)
            if cohort == "train":
                curves = []
                for label, data in [("current", df[df.year == 2019]), ("expanded", df)]:
                    res = agg(data, ["engine", "scale"]).reset_index()
                    res["J"] = 0.65 * res.growth + 0.35 * res.iou - 0.08 * res.false_growth
                    res["fit"] = label
                    curves.append(res)
                curves = pd.concat(curves, ignore_index=True)
                curves.to_csv(OUT / "physics_fit.csv", index=False)
                chosen = curves.loc[curves.groupby(["fit", "engine"]).J.idxmax()]
                chosen.to_csv(OUT / "physics_choices.csv", index=False)
            else:
                frames = [df[df.scale == 1].assign(fit="frozen")]
                for r in chosen.itertuples():
                    frames.append(df[(df.engine == r.engine) & (df.scale == r.scale)].assign(fit=r.fit))
                data = pd.concat(frames)
                for col in [[], ["region"], ["fuel"]]:
                    panel = agg(data, ["fit", "engine"] + col)
                    panel.to_csv(OUT / ("physics_" + (col or ["scores"])[0] + ".csv"))
                data.to_csv(OUT / "physics_predictions.csv", index=False)
            rows.append(df)
    pd.concat(rows).to_csv(CACHE / "sweep.csv", index=False)
    print(time.time() - start)
