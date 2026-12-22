"""Derive issue-only examples from the existing integration mocks and the archived 2019 example."""

import json
from pathlib import Path
from scripts.predict_phase3 import load_input
from fireline.integration.scenario import Scene, development_input

DATA = Path("integration/phase6/inputs")
SOURCE = Path(
    "artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz"
)


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    for name in [
        "firefighting_intervention",
        "rapid_propagation",
        "active_slow_fire",
        "high_susceptibility",
        "model_ar35846_2019",
    ]:
        if name.startswith("model"):
            d = development_input(load_input(SOURCE), name)
        else:
            d = json.loads(Path("integration/mocks/scenarios", name, "environment.json").read_text())
        s = Scene(d)
        out = s.export()
        if s.synthetic:
            out["weather_sequence"][0]["temporal_origin"] = "synthetic"
            out["notes"] = [
                "Synthetic scenario from the original v1 integration fixtures. Issue fields only."
            ]
            out["layer_provenance"] = {}
        Scene(out)
        print(name, s.seed.sum(), s.burnable.sum())
        (DATA / (name + ".json")).write_text(
            json.dumps(out, allow_nan=False, separators=(",", ":")), encoding="utf8"
        )


if __name__ == "__main__":
    main()
