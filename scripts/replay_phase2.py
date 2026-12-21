"""Run against git archive of 3e8d973 fireline + configs in artifacts/benchmarks/p2snapshot."""

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path("artifacts/benchmarks/p2snapshot").resolve()))
import pandas as pd
import psutil
from fireline.react import benchmark as b
from fireline.react.rothermel import RothermelParams

if "p2snapshot" not in Path(b.__file__).parts:
    raise RuntimeError("Missing baseline archive")


def replay(row):
    event, cohort = row.event_id, row.cohort
    stem = f"artifacts/processed/compact_conus/historical/pyrostack_{event}_g64x64_100m"
    if event[-8:-4] != "2023" or (row.npz_path, row.meta_path) != (stem + ".npz", stem + ".json"):
        raise ValueError(event)
    inc = b._load_incident_for_sim(Path(row.npz_path), Path(row.meta_path))
    if inc["year"] != 2023 or inc["event_id"] != event:
        raise ValueError(event)

    def roth(**kw):
        return b.RothermelTravelTimeModel(RothermelParams(ros_scale=0.2, waf_scale=0.7, **kw))

    models = dict(
        persistence=b.PersistenceModel(),
        isotropic_ca=b.IsotropicCAModel(0.005),
        anisotropic_ca=b.AnisotropicCAModel(0.01, 0.08),
        rothermel_cal=roth(),
    )
    if cohort == "wildfire_only":
        models.update(
            rothermel_uncal=b.RothermelTravelTimeModel(),
            canopy_waf=roth(use_canopy_waf=True),
            no_wind=roth(wind_factor_scale=0),
            no_slope=roth(slope_factor_scale=0),
            no_wind_limit=roth(apply_wind_limit=False),
        )
    out = []
    for mode in ("original", "hourly"):
        if mode == "hourly":
            inc["wx_ts"] = inc["wx_ts"].as_unit("ns")
            models = {
                k: v
                for k, v in models.items()
                if k in ("anisotropic_ca", "rothermel_cal", "canopy_waf", "rothermel_uncal")
            }
        for name, model in models.items():
            r = b._simulate_incident_rollout(inc, model)
            out.append(
                dict(
                    event_id=event,
                    cohort=cohort,
                    model=mode + "_" + name,
                    rollout_ms=r["rollout_ms"],
                    n_sim_steps=r["n_sim_steps"],
                    first_iou=r["step_results"][0]["iou"],
                    first_growth=r["step_results"][0]["new_burn_iou"],
                    boundary=r["sim_boundary_crossed"],
                    **r["final"],
                )
            )
    return out, psutil.Process().memory_info().peak_wset


if __name__ == "__main__":
    t = time.perf_counter()
    df = pd.read_csv("reports/phase_2/preprocessing_manifest_750.csv")
    val = df[(df.year == 2023) & (df.split_chronological_conus == "val") & (df.status == "ok")]
    from types import SimpleNamespace

    records = [SimpleNamespace(**row) for row in val.to_dict("records")]
    if len(records) != 263:
        raise ValueError("Incomplete cohort")
    results = []
    peak = 0
    with ProcessPoolExecutor(6) as pool:
        for j, (data, rss) in enumerate(pool.map(replay, records), 1):
            results.extend(data)
            peak = max(peak, rss)
            if j % 10 == 0 or j == len(records):
                print(j, round(time.perf_counter() - t, 1), peak, flush=True)
                pd.DataFrame(results).to_csv("reports/phase_2_1/replay.csv", index=False)
