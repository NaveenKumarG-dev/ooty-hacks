"""Supplementary diagnostics on the frozen development results only."""

from pathlib import Path
import json, time, hashlib
import pandas as pd
import numpy as np
import torch
from fireline.predictive import Predictor
from fireline.predictive.inputs import project
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState
from fireline.predictive.inputs import WX_KEYS

OUT = Path("reports/phase_3")
DATA = Path("artifacts/processed/phase3_v1")


def audit():
    torch.set_num_threads(2)
    engine = Predictor("artifacts/models/phase3_v1", True)
    counts = {}
    for name, m in engine.models.items():
        if name == "logistic":
            counts[name] = len(m["beta"]) + 1
        elif name.endswith("net"):
            counts[name] = sum(a.numel() for a in m.parameters())
        elif name == "xgboost":
            counts[name] = sum(t.count("leaf=") for t in m.get_dump())
        else:
            counts[name] = sum(t["num_leaves"] for t in m.dump_model()["tree_info"])
    rows = []
    df = pd.read_csv(OUT / "samples.csv")
    for tile, g in df.groupby("tile"):
        eid = g.iloc[0].event_id
        if eid[-8:-4] not in {"2019", "2023"} or tile.split("_")[0] != eid:
            raise ValueError(tile)
        path = DATA / (tile + ".npz")
        with np.load(path) as z:
            obs = z["truth"]
            vm = z["valid"]
            area = z["area"][0]
            seed = project(area, z["wy"], z["wx"]) >= 0.5
            rows.append(
                dict(
                    tile=tile,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    seed_disagree=int((seed != obs[0]).sum()),
                    invalid=int((~vm).sum()),
                    no_space=int((~(~obs[0] & vm[0] & vm[1:]).any((1, 2))).sum()),
                    reversals=int((obs[:-1] & ~obs[1:] & vm[:-1] & vm[1:]).sum()),
                )
            )
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "grid_audit.csv", index=False)
    print(d.iloc[:, 2:].sum())
    print(d[d.no_space > 0].tile.tolist())
    timings = []
    model = Predictor("artifacts/models/phase3_v1")
    for g in df[(df.split == "train") & (df.h == 48) & (df.anchor.isna())].head(21).itertuples():
        if g.event_id[-8:-4] != "2019":
            raise ValueError("Train only")
        p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{g.event_id}_g64x64_100m.npz"
        inc = _load_incident_for_sim(p, p.with_suffix(".json"))
        j = weather_index(inc["wx_ts"], inc["fire_ts"][0])
        w = WeatherState(*(inc["wx_stack"][k][j] for k in WX_KEYS))
        with np.load(p) as z:
            frp = np.nan_to_num(
                z["fire_data"][
                    0, json.loads(p.with_suffix(".json").read_text())["fire_channels"].index("frp_w_m2")
                ]
            )
        start = time.perf_counter()
        pred = model.predict(inc["scenario"], w, frp)
        timings.append(1000 * (time.perf_counter() - start))
        with np.load(DATA / (g.tile + ".npz")) as data:
            expected = engine.probabilities(data["x"])
            if g.fold == 1:
                # Fold 1 physics params match full_train exactly; folds 0 and 2 use fold-specific calibration.
                np.testing.assert_allclose(pred.growth_probability, expected[engine.event], atol=1e-6)
                np.testing.assert_allclose(pred.new_burn_probability, expected[engine.spatial], atol=1e-6)
        from fireline.predictive.inputs import simulate, features, HOURS

        arr_full = simulate(inc["scenario"], [w], engine.config["physics"], 48)
        x_full = np.stack([features(inc["scenario"], w, frp, arr_full, h) for h in HOURS])
        expected_full = engine.probabilities(x_full)
        np.testing.assert_allclose(pred.growth_probability, expected_full[engine.event], atol=1e-6)
        np.testing.assert_allclose(pred.new_burn_probability, expected_full[engine.spatial], atol=1e-6)
    assert len(timings) == 21
    summary = dict(
        parameters_or_leaves=counts,
        ms=timings,
        median_ms=np.median(timings[1:]),
        p95_ms=np.percentile(timings[1:], 95),
    )
    print(summary)
    (OUT / "runtime.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    audit()
