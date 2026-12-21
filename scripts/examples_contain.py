"""Generate actual responses from synthetic simulations, keeping the original fixtures."""

import json
from pathlib import Path
import torch
from fireline.contain import build, response
from fireline.contain.scenarios import ROOT, Predictor


def main():
    torch.set_num_threads(2)
    predictor = Predictor(ROOT)
    for key, name in [
        ("firefighting_intervention", "assets"),
        ("resource_exhausted", "exhaustion"),
        ("limited_resources", "limited"),
    ]:
        path = Path("integration/mocks/phase4") / key
        path.mkdir(parents=True, exist_ok=True)
        case = build(name, predictor)
        sim = case.start("aniso", "rolling", False)
        base = case.start("aniso", "none", False)
        for i in range(1, 73):
            sim.step(case.weather[0])
            base.step(case.weather[0])
            if i == 7 or i == 72:
                obj = response(sim, base, key, legacy_synthetic=True)
                (path / ("contain.json" if i == 7 else "final.json")).write_text(
                    json.dumps(obj, allow_nan=False, indent=2)
                )
                print(key, i, obj["status"], len(obj["recommendations"]), len(sim.events))
        (path / "executed.json").write_text(json.dumps(sim.events, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
