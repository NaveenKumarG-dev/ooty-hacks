"""Unannounced observed weather update. No future weather is visible in a planning call."""

from concurrent.futures import ProcessPoolExecutor
import time
import numpy as np
import pandas as pd
import torch

from fireline.research.portfolio import allocate
from fireline.selection.dispatch import passive
from fireline.selection.offline import dispatch
from scripts.p51_heads import observed, weather
from scripts.p5_control import make, Predictor, ROOT
from scripts.p52_data import OUT
from scripts.p52_control import panel


def run(tile):
    torch.set_num_threads(1)
    case = make(tile, Predictor(ROOT))
    inc, initial, _, _ = observed(tile, 0)
    baseline = pd.read_csv(OUT / "control.csv").query("tile==@tile and h==12").set_index("model")
    rows = []
    for mode in ["none", "both", "line", "portfolio"]:
        sim = dispatch(case, mode) if mode in ("both", "none") else allocate(case, mode)
        for _ in range(36):
            sim.step(initial)
        if mode == "portfolio":
            assert baseline.loc[mode, "choice"] == "0-" + sim.choices[0][1]
        update = weather(inc, inc["fire_ts"][0] + pd.Timedelta(hours=6))
        for _ in range(36):
            sim.step(update)
        for h in (12, 24):
            if h == 24:
                for _ in range(72):
                    passive(sim, update)
            m = sim.metrics()
            rows.append(
                dict(
                    tile=tile,
                    event_id=tile.split("_")[0],
                    h=h,
                    panel="update",
                    model=mode,
                    choice=" ".join(f"{i}-{s}" for i, s in getattr(sim, "choices", ())),
                    observed_min=m["contain_min"] or h * 60,
                    **m,
                )
            )
    return rows


if __name__ == "__main__":
    start = time.perf_counter()
    a = panel()
    b = pd.read_csv(OUT / "panel.csv").query("panel!='fixture'")
    assert a.tile.tolist() == b.tile.tolist()
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(run, a.query("panel=='reserve'").tile))
    d = pd.DataFrame(sum(results, []))
    d["avoided"] = d.groupby(["tile", "h"]).burned_km2.transform("first") - d.burned_km2
    d.to_csv(OUT / "stress.csv", index=False)
    print(
        d.groupby(["h", "model"])[
            [
                "avoided",
                "violations",
                "line_m",
                "asset_km2",
                "travel_km",
                "planner_s",
                "contained",
                "escape",
            ]
        ]
        .mean()
        .round(5)
        .to_string()
    )
    print("seconds", time.perf_counter() - start)
