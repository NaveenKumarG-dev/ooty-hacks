"""Train-only calibration and independent development hindcasts. Run from repository root."""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
import psutil

from fireline.react.benchmark import _load_incident_for_sim, _simulate_incident_rollout, weather_index
from fireline.react.models import (
    RothermelTravelTimeModel,
    IsotropicCAModel,
    AnisotropicCAModel,
    PersistenceModel,
    _advance_travel_time_wavefront,
)
from fireline.react.rothermel import compute_rothermel_field, RothermelParams
from fireline.react.fuel_models import build_fuel_arrays, FBFM40_TABLE
from fireline.evaluation.metrics import evaluate_prediction

OUT = Path("reports/phase_2_1")
CACHE = Path("artifacts/benchmarks/phase21")
WORKERS = 4
CA = "CA4185912384020230815"
SCALES = [0.025, 0.05, 0.10, 0.2, 0.4, 0.8]
WAF = [0.35, 0.7, 1.0]
ISO = [0.0005, 0.001, 0.0015, 0.002, 0.003, 0.004, 0.005]
ANISO = [0.001, 0.002, 0.003, 0.005, 0.01]


def records(train):
    year, split = (2019, "train") if train else (2023, "val")
    d = pd.read_csv("reports/phase_1_1/split_assignments_v2.csv")
    d = d[(d.year == year) & (d.split_chronological_conus == split)]
    if train:
        d = d[d.cohort == "wildfire_only"]
    if len(d) != (174 if train else 263) or not d.event_id.is_unique:
        raise ValueError("Cohort mismatch")
    return d.sort_values("event_id").to_dict("records")


def load(row, train):
    year = 2019 if train else 2023
    eid = row["event_id"]
    if row["year"] != year or eid[-8:-4] != str(year):
        raise ValueError("Year mismatch")
    p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{eid}_g64x64_100m"
    inc = _load_incident_for_sim(p.with_suffix(".npz"), p.with_suffix(".json"))
    ft, wt = inc["fire_ts"], inc["wx_ts"]
    if (
        inc["year"] != year
        or not (ft.diff()[1:] == pd.Timedelta(hours=12)).all()
        or not (wt.diff()[1:] == pd.Timedelta(hours=1)).all()
    ):
        raise ValueError(eid)
    horizon = min(len(ft) - 1, 4)
    start = weather_index(wt, ft[0])
    if wt[start] != ft[0] or wt[-1] < ft[horizon] - pd.Timedelta(hours=1):
        raise ValueError("Missing weather")
    sc = inc["scenario"]
    codes = sc.fuel_code_40[sc.initial_fire_mask].astype(int)
    groups = [FBFM40_TABLE[c].group for c in codes if c in FBFM40_TABLE and c >= 101]
    group = max(sorted(set(groups)), key=groups.count) if groups else "none"
    info = dict(
        event_id=eid,
        year=year,
        cohort=row["cohort"],
        region=row["macro_region"],
        group=group,
        initial=len(codes),
        eligible=len(groups),
        rotation=inc["north_rotation_deg"],
        first_weather=start,
        hours=horizon * 12,
        clipped=row.get("touches_domain_boundary"),
        fold=int(sha256(eid.encode()).hexdigest(), 16) % 3,
    )
    return inc, info


def train_one(row):
    inc, info = load(row, True)
    sc = inc["scenario"]
    h = info["hours"]
    target = inc["farea"][h // 12]
    valid = inc["eval_valid"][h // 12]
    results = []
    # Coalesce identical forcing for calibration only. Compare selected masks against 10-min runs.
    for rate in ISO:
        r = _simulate_incident_rollout(
            dict(inc, scenario=replace(sc, time_step_min=720)), IsotropicCAModel(rate)
        )
        results.append(dict(**info, model="iso", rate=rate, **r["final"]))
    for rate in ANISO:
        for wc in (0.04, 0.08):
            r = _simulate_incident_rollout(
                dict(inc, scenario=replace(sc, time_step_min=60)), AnisotropicCAModel(rate, wc)
            )
            results.append(dict(**info, model="aniso", rate=rate, wind=wc, **r["final"]))
    fuel, burn, _ = build_fuel_arrays(sc.fuel_code_40, sc.operational_valid_mask)
    codes = sc.fuel_code_40
    for waf in WAF:
        cfgs = [(scale, 1.0, 1.0) for scale in SCALES]
        # Single pre-specified contrast. Grass is more discontinuous at landscape scale.
        cfgs += [(scale, 0.25, 2.0) for scale in SCALES]
        arrivals = [np.where(sc.initial_fire_mask, 0.0, np.inf) for _ in cfgs]
        progresses = [np.zeros((16, 64, 64)) for _ in cfgs]
        scales = [
            s
            * np.where(
                (codes >= 101) & (codes <= 109), g, np.where((codes >= 141) & (codes <= 189), wood, 1.0)
            )
            for s, g, wood in cfgs
        ]
        for j in range(h):
            t = j * 60.0
            wx = inc["wx_stack"]
            i = info["first_weather"] + j
            f = compute_rothermel_field(
                fuel,
                burn,
                sc.slope_deg,
                sc.aspect_deg,
                *(wx[k][i] for k in ("ws", "wd", "m1", "m10", "m100", "lh", "lw")),
                canopy_cover_pct=sc.canopy_cover_pct,
                params=RothermelParams(waf_scale=waf, use_canopy_waf=True, max_ros_ms=np.inf),
            )
            for arr, prog, scale in zip(arrivals, progresses, scales):
                ros = np.minimum(f.ros_head_ms * scale, 3.0).astype(np.float32)
                _advance_travel_time_wavefront(
                    arr,
                    prog,
                    burn,
                    ros,
                    f.eccentricity,
                    f.head_dir_u,
                    f.head_dir_v,
                    t,
                    t + 60.0,
                    100.0,
                    120.0,
                )
        for (scale, g, wood), arr in zip(cfgs, arrivals):
            metrics = evaluate_prediction(sc.initial_fire_mask, np.isfinite(arr), target, valid)
            results.append(
                dict(
                    **info,
                    model="global" if g == 1 else "grouped",
                    rate=scale,
                    waf=waf,
                    grass=g,
                    woody=wood,
                    **metrics,
                )
            )
    return results, psutil.Process().memory_info().peak_wset


def select(d):
    keys = ["model", "rate", "wind", "waf", "grass", "woody"]

    def rank(data):
        table = (
            data.groupby(keys, dropna=False)[
                ["iou", "new_burn_iou", "area_mae_km2", "area_bias_km2", "direction_err_deg"]
            ]
            .mean()
            .reset_index()
        )
        table["score"] = (table.iou + table.new_burn_iou) / 2
        return table.sort_values("score", ascending=False)

    def configs(data):
        return json.loads(rank(data).drop_duplicates("model").set_index("model").to_json(orient="index"))

    selected = configs(d)
    rank(d).to_csv(OUT / "grid.csv", index=False)
    oof, folds = [], []
    for fold in range(3):
        chosen = configs(d[d.fold != fold])
        folds.append(chosen)
        for name, pars in chosen.items():
            v = d[(d.fold == fold) & (d.model == name)]
            for key in keys[1:]:
                if pars[key] is not None:
                    v = v[v[key] == pars[key]]
            oof.append(v)
    val = pd.concat(oof)
    if len(val) != 174 * 4:
        raise ValueError("Incomplete folds")
    val.to_csv(OUT / "oof.csv", index=False)
    summary = val.groupby("model")[["iou", "new_burn_iou", "area_mae_km2", "area_bias_km2"]].mean()
    summary["J"] = (summary.iou + summary.new_burn_iou) / 2
    winner = "grouped" if summary.J.grouped > summary.J["global"] + 0.005 else "global"
    manifest = dict(
        year=2019,
        n=174,
        objective="mean(final IoU)/2 + mean(growth IoU | growth)/2",
        fold="sha256(event_id) as integer mod 3",
        fold_choices=folds,
        full_train=selected,
        out_of_fold=json.loads(summary.to_json(orient="index")),
        physics=winner,
        decision="require grouped OOF J > global OOF J + 0.005",
    )
    (OUT / "calibration.json").write_text(json.dumps(manifest, indent=2))
    print(summary, winner, selected)


def calibrated_models():
    manifest = json.loads((OUT / "calibration.json").read_text())
    c = manifest["full_train"]

    def params(name):
        r = c[name]
        return RothermelParams(
            ros_scale=r["rate"],
            waf_scale=r["waf"],
            use_canopy_waf=True,
            grass_scale=r["grass"],
            woody_scale=r["woody"],
        )

    return dict(
        iso=IsotropicCAModel(c["iso"]["rate"]),
        aniso=AnisotropicCAModel(c["aniso"]["rate"], c["aniso"]["wind"]),
        grouped=RothermelTravelTimeModel(params("grouped")),
        uniform=RothermelTravelTimeModel(params("global")),
    ), params(manifest["physics"])


def validate_one(row):
    inc, info = load(row, False)
    models, p = calibrated_models()
    models["persistence"] = PersistenceModel()
    if row["cohort"] == "wildfire_only":
        fixed = RothermelParams(ros_scale=0.2, waf_scale=0.7, use_canopy_waf=True, apply_wind_limit=True)
        models.update(
            iso_fixed=IsotropicCAModel(0.005),
            aniso_fixed=AnisotropicCAModel(0.01, 0.08),
            raw=RothermelTravelTimeModel(),
            fixed=RothermelTravelTimeModel(fixed),
            same_input=RothermelTravelTimeModel(fixed),
            no_canopy_fixed=RothermelTravelTimeModel(replace(fixed, use_canopy_waf=False)),
        )
        for name, kw in (
            ("no_wind", dict(wind_factor_scale=0)),
            ("no_slope", dict(slope_factor_scale=0)),
            ("no_canopy", dict(use_canopy_waf=False)),
            ("limit", dict(apply_wind_limit=True)),
            ("grid_wind", {}),
        ):
            models[name] = RothermelTravelTimeModel(replace(p, **kw))
    output = []
    masks = dict(
        initial=inc["farea"][0],
        target=inc["farea"][info["hours"] // 12],
        valid=inc["eval_valid"][info["hours"] // 12],
        fuel=inc["scenario"].fuel_code_40,
    )
    info["clipped"] = bool(inc["domain_integrity"]["touches_domain_boundary"])
    info["conflicts"] = int((masks["initial"] & ~inc["scenario"].operational_valid_mask).sum())
    for label, model in models.items():
        wx = inc["wx_stack"]
        if label in ("same_input", "grid_wind"):
            wx = dict(wx, wd=inc["raw_wd"])
        r = _simulate_incident_rollout(dict(inc, wx_stack=wx), model)
        masks[label] = r["pred_masks"][-1]
        if (masks["initial"] & ~masks[label]).any():
            raise RuntimeError("Lost initial fire")
        output.append(
            dict(
                **info,
                model=label,
                rollout_ms=r["rollout_ms"],
                n_sim_steps=r["n_sim_steps"],
                first_iou=r["step_results"][0]["iou"],
                first_growth=r["step_results"][0]["new_burn_iou"],
                boundary=r["sim_boundary_crossed"],
                wind_ms=r["mean_ws_ms"],
                **r["final"],
            )
        )
    np.savez_compressed(CACHE / (inc["event_id"] + ".npz"), **masks)
    return output, psutil.Process().memory_info().peak_wset


def batch(train):
    t = time.perf_counter()
    CACHE.mkdir(exist_ok=True, parents=True)
    rows = records(train)
    output, peak = [], 0
    dest = OUT / ("training.csv" if train else "validation.csv")
    with ProcessPoolExecutor(WORKERS) as pool:
        for j, (data, rss) in enumerate(pool.map(train_one if train else validate_one, rows), 1):
            output.extend(data)
            peak = max(peak, rss)
            if j % 10 == 0 or j == len(rows):
                print(j, round(time.perf_counter() - t, 2), peak, flush=True)
    d = pd.DataFrame(output)
    d.to_csv(dest, index=False)
    if train:
        select(d)


if __name__ == "__main__":
    if sys.argv[1] not in ("train", "validate"):
        raise ValueError("Use train or validate")
    batch(sys.argv[1] == "train")
