"""Reproduce the paired offline suite. Writes only version-specific Phase 4 results."""

import os

os.environ["OMP_NUM_THREADS"] = "1"
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from dataclasses import asdict
from time import perf_counter
import json, hashlib
import pandas as pd
import torch
from fireline.contain.scenarios import SYNTH, HIST, ROOT, build, compare, Predictor, SPECS, Settings

OUT = Path("reports/phase_4")


def run(name):
    torch.set_num_threads(1)
    case = build(name, Predictor(ROOT))
    meta = dict(
        case=name,
        source="train_2019" if name in HIST else "synthetic",
        initial=int(case.scenario.initial_fire_mask.sum()),
        weather=[
            [float(w.wind_speed_ms.mean()), float(w.wind_dir_from_deg.mean())] for w in case.weather
        ],
        fleet=[asdict(a) for a in case.fleet],
        depot=case.depot,
        prevent=case.prevent is not None,
        growth=float(case.prediction.growth_probability[0]),
    )
    rows = []
    for engine in ("aniso", "grouped"):
        rows.extend(compare(case, engine))
    print(name, round(sum(r["total_s"] for r in rows), 2), sum(r["violations"] for r in rows), flush=True)
    return meta, rows


if __name__ == "__main__":
    start = perf_counter()
    OUT.mkdir(exist_ok=True, parents=True)
    for name, digest in json.loads(Path("reports/phase_3/react_freeze.json").read_text()).items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Frozen model changed")
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(run, SYNTH + HIST))
    df = pd.DataFrame([r for _, rows in results for r in rows])
    df.to_csv(OUT / "runs.csv", index=False)
    manifest = dict(
        seed=2026,
        workers=3,
        settings=asdict(Settings()),
        specs={k: asdict(v) for k, v in SPECS.items()},
        scenarios=[m for m, _ in results],
        elapsed_s=perf_counter() - start,
    )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(df.groupby(["engine", "policy"])[["avoided_km2", "contained", "violations", "total_s"]].mean())
