"""Audit development payloads and compare serial, warm runtime on matched cases."""

import json
import sys
from hashlib import sha256
from pathlib import Path
import numpy as np
import pandas as pd
import psutil

old = "--original" in sys.argv
if old:
    sys.path.insert(0, str(Path("artifacts/benchmarks/p2snapshot").resolve()))

from fireline.react import benchmark as b

if old != ("p2snapshot" in Path(b.__file__).parts):
    raise RuntimeError("Incorrect source version")
out = Path("reports/phase_2_1")
prepared = pd.read_csv("reports/phase_2/preprocessing_manifest_750.csv")
dev = prepared[(prepared.year.isin([2019, 2023])) & (prepared.status == "ok")]
dev = dev[(dev.year == 2023) | (dev.cohort == "wildfire_only")].sort_values("event_id")
if len(dev) != 437 or not dev.event_id.is_unique:
    raise ValueError("Cohort mismatch")
rows = []
for r in dev.itertuples():
    if (
        r.event_id[-8:-4] != str(r.year)
        or r.split_chronological_conus != {2019: "train", 2023: "val"}[r.year]
    ):
        raise ValueError("Invalid assignment")
    stem = f"artifacts/processed/compact_conus/historical/pyrostack_{r.event_id}_g64x64_100m"
    if r.npz_path != stem + ".npz" or r.meta_path != stem + ".json":
        raise ValueError("Invalid development path")
    if not old:
        data = Path(r.meta_path).read_bytes()
        meta = json.loads(data)
        assert meta["year"] == r.year and meta["incident_id"] == r.event_id
        wx = pd.to_datetime(meta["weather_timestamps_utc"], utc=True)
        times = pd.to_datetime(meta["fire_timestamps_utc"], utc=True)
        end = times[min(4, len(times) - 1)]
        wx = wx[: max(24, (wx <= end + pd.Timedelta(hours=2)).sum())]
        t = pd.date_range(times[0], end, freq="10min", inclusive="left")
        legacy = np.clip(np.searchsorted(wx.asi8, t.as_unit("ns").asi8, side="right") - 1, 0, len(wx) - 1)
        correct = wx.searchsorted(t, side="right") - 1
        assert (wx[correct] <= t).all() and (t - wx[correct] < pd.Timedelta(hours=1)).all()
        rows.append(
            dict(
                event_id=r.event_id,
                year=r.year,
                split=r.split_chronological_conus,
                cohort=r.cohort,
                steps=len(t),
                old_distinct=len(set(legacy)),
                old_future=int((wx[legacy] > t).sum()),
                new_distinct=len(set(correct)),
                sidecar_sha256=sha256(data).hexdigest(),
                npz_sha256=sha256(Path(r.npz_path).read_bytes()).hexdigest(),
            )
        )
if rows:
    pd.DataFrame(rows).to_csv(out / "inputs.csv", index=False)

wf = dev[(dev.year == 2023) & (dev.cohort == "wildfire_only")].iloc[::17]
runtime = []
for j, r in enumerate(wf.itertuples()):
    inc = b._load_incident_for_sim(Path(r.npz_path), Path(r.meta_path))
    if old:
        inc["wx_ts"] = inc["wx_ts"].as_unit("ns")
    else:
        inc["wx_stack"]["wd"] = inc["raw_wd"]
    model = b.RothermelTravelTimeModel(
        b.RothermelParams(ros_scale=0.2, waf_scale=0.7, use_canopy_waf=True, apply_wind_limit=True)
    )
    result = b._simulate_incident_rollout(inc, model)
    if j:
        runtime.append(
            dict(
                event_id=r.event_id,
                steps=result["n_sim_steps"],
                ms=result["rollout_ms"],
                peak_bytes=psutil.Process().memory_info().peak_wset,
                iou=result["final"]["iou"],
            )
        )
name = "old" if old else "new"
pd.DataFrame(runtime).to_csv(out / f"serial_{name}.csv", index=False)
