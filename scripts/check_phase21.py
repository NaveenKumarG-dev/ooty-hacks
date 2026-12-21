"""Independent checks on the locked-out development benchmark, plus California rewindowing."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.adapters.base import AdapterConfig
from fireline.data.feature_registry import FeatureRegistry
from fireline.data.compact_storage import save_compact_sample
from fireline.react.models import IsotropicCAModel
from fireline.react.environment import SimulationScenario, WildfireSimEnv, WeatherState
from fireline.react.benchmark import _simulate_incident_rollout, _load_incident_for_sim
from phase21 import records, load, calibrated_models, CA, OUT, CACHE


def california():
    src = Path("datasets/PyroStack/fires_2023/cubes") / CA
    cfg = AdapterConfig.load(Path("configs/adapters/pyrostack.yaml"))
    registry = FeatureRegistry.load()
    with rasterio.open(src / "fire_spread/farea.tif") as data:
        r, c = np.where(data.read(1) > 0)
    sample = PyroStackAdapter(cfg, registry).load_sample(
        source=src, year=2023, region="CONUS", max_weather_steps=110, max_fire_steps=5
    )
    paths = save_compact_sample(
        sample, src, cfg, registry, CACHE / "recentered", "float32", crop_to_domain=True
    )
    inc = _load_incident_for_sim(*paths)
    models, _ = calibrated_models()
    out = dict(
        native_row=r.tolist(),
        native_col=c.tolist(),
        source=sample.metadata.initialization_mode,
        anchor=[sample.metadata.spatial.anchor_x, sample.metadata.spatial.anchor_y],
        new_observed_cells=inc["farea"].sum(axis=(1, 2)).tolist(),
    )
    assert out["new_observed_cells"][0] > 0
    masks = dict(initial=inc["farea"][0], target=inc["farea"][4])
    for label, model in models.items():
        result = _simulate_incident_rollout(inc, model)
        out[label] = result["final"]
        masks[label] = result["pred_masks"][-1]
    np.savez_compressed(CACHE / "recentered.npz", **masks)
    (OUT / "california.json").write_text(json.dumps(out, indent=2))


def check_training():
    raw = pd.read_csv(OUT / "training.csv")
    checks = []
    for row in records(True)[::17]:
        inc, info = load(row, True)
        models, _ = calibrated_models()
        for label, model in models.items():
            r = _simulate_incident_rollout(inc, model)
            name = "global" if label == "uniform" else label
            pars = json.loads((OUT / "calibration.json").read_text())["full_train"][name]
            v = raw[(raw.event_id == row["event_id"]) & (raw.model == name) & (raw.rate == pars["rate"])]
            for key in ("wind", "waf"):
                if pars[key] is not None:
                    v = v[v[key] == pars[key]]
            assert len(v) == 1
            checks.append(
                dict(
                    event=row["event_id"],
                    model=name,
                    elapsed_ms=r["rollout_ms"],
                    delta_cells=round(100 * (r["final"]["pred_area_km2"] - v.pred_area_km2.iloc[0])),
                    delta_iou=r["final"]["iou"] - v.iou.iloc[0],
                )
            )
    d = pd.DataFrame(checks)
    d.to_csv(OUT / "time_consistency.csv", index=False)
    assert d.delta_cells.abs().max() == 0 and d.delta_iou.abs().max() < 1e-12


def grid():
    a = np.zeros((64, 64))
    init = a.astype(bool)
    init[32, 32] = True
    sc = SimulationScenario(a, a, a, a + 102, init)
    env = WildfireSimEnv(sc, IsotropicCAModel(1.0))
    for _ in range(6):
        env.step(WeatherState(*[a] * 7))
    r, c = np.indices(a.shape)
    d = np.hypot(r - 32, c - 32)
    idx = (d > 0) & (d <= 30)
    err = env.arrival_time_min[idx] * 60 / (100 * d[idx]) - 1
    assert err.max() < 0.028 and err.min() > -1e-12
    pd.DataFrame(
        dict(angle=np.arctan2(32 - r[idx], c[idx] - 32), radius=d[idx], delay_pct=100 * err)
    ).to_csv(OUT / "grid_bias.csv", index=False)


if __name__ == "__main__":
    grid()
    california()
    check_training()
