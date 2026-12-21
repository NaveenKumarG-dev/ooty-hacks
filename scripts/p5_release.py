"""Package derived models only and produce wire-compatible, offline examples."""

import hashlib, json, zipfile, time
from pathlib import Path
import pandas as pd, numpy as np, torch
from fireline.refinement.spatial import ROOT, Refined
from fireline.refinement.ignition import recorded_start
from scripts.predict_phase3 import load_input
from scripts.p5_ignition import SRC, OUT

EX = Path("integration/mocks/phase5")


def package():
    dest = Path("releases/phase5_v2.zip")
    freeze = json.loads((OUT / "spatial_freeze.json").read_text())
    files = sorted(set(freeze) | {"hazard.pt", "hazard.json"})
    checks = {}
    with zipfile.ZipFile(dest, "w") as z:
        for f in files:
            data = (ROOT / f).read_bytes()
            checks[f] = hashlib.sha256(data).hexdigest()
            if f in freeze and freeze[f] != checks[f]:
                raise ValueError("Model drift")
            z.writestr(zipfile.ZipInfo("phase5_v2/" + f), data, compress_type=zipfile.ZIP_DEFLATED)
    (OUT / "release.json").write_text(
        json.dumps(dict(sha256=hashlib.sha256(dest.read_bytes()).hexdigest(), files=checks), indent=2)
    )


def example():
    EX.mkdir(exist_ok=True, parents=True)
    w = pd.read_csv(SRC / "roseburg.csv", skiprows=12)
    w.index = pd.to_datetime(w.YEAR * 1000 + w.DOY, format="%Y%j")
    day = pd.Timestamp("2023-07-15")
    doc = recorded_start("roseburg", day, w.loc[day - pd.Timedelta(days=31) : day - pd.Timedelta(days=2)])
    (EX / "odf.json").write_text(json.dumps(doc, indent=2))
    j = json.loads(Path("integration/mocks/model_generated/ar35846_2019_react_forecast.json").read_text())
    p = Path("artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz")
    sample = load_input(p)
    model = Refined()
    start = time.perf_counter()
    a = model.predict_canonical(sample, j["issue_time_utc"])
    assert np.array_equal(j["initial_fire_mask"], a.cumulative_mask[0] & ~a.new_burn_mask[0])
    j.update(
        model_id=a.model,
        model_version="phase5_v2",
        physics_arrival_time_min=None,
        inference_latency_ms=1000 * (time.perf_counter() - start),
        notes=["2019 development example. Soft gate applied to scores. Binary gate disabled."],
        limitations=["Observational model with issue weather persistence. No intervention effects."],
    )
    for i, h in enumerate(j["horizons"]):
        prob = a.new_burn_probability[i]
        mask = a.new_burn_mask[i]
        total = a.cumulative_mask[i]
        u = a.uncertainty[i]
        h.update(
            growth_probability=float(a.growth_probability[i]),
            growth_gate_threshold=0.0,
            growth_gate_open=True,
            spatial_probability_threshold=model.cfg["threshold"],
            new_burn_probability=prob.tolist(),
            new_burn_mask=mask.tolist(),
            cumulative_mask=total.tolist(),
            uncertainty_entropy_bits=u.tolist(),
            new_burned_cells=int(mask.sum()),
            new_burned_area_km2=float(mask.sum() * 0.01),
            cumulative_burned_cells=int(total.sum()),
            cumulative_burned_area_km2=float(total.sum() * 0.01),
            mean_uncertainty_bits=float(u.mean()),
            max_uncertainty_bits=float(u.max()),
            perimeter_geojson=None,
        )
    (EX / "react.json").write_text(json.dumps(j, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    torch.set_num_threads(2)
    package()
    example()
