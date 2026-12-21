"""Matched intervention comparisons, including a fresh geography-separated panel."""

from concurrent.futures import ProcessPoolExecutor
import time, hashlib
import numpy as np, pandas as pd, torch
from fireline.research.portfolio import allocate
from fireline.selection.dispatch import passive
from fireline.selection.offline import dispatch
from scripts.p5_control import make, Predictor, ROOT
from scripts.p52_data import OUT, manifest, distances, separation
from scripts.p51_stats import CONTROL


def panel():
    d = manifest(False).query("h==12").reset_index(drop=True)
    sep = separation().set_index("tile").loc[d.tile].reset_index()
    assert np.array_equal(d.tile, sep.tile)
    legacy = pd.concat([pd.read_csv(f"reports/phase_5/control{s}_cases.csv") for s in ("", "_extra")])
    fixed = d[d.tile.isin(legacy.tile)]
    assert len(fixed) == 31
    taken = fixed.index.tolist()
    candidates = d[~d.event_id.isin(fixed.event_id) & (sep.nearest_m >= 10000)].copy()
    candidates["key"] = candidates.tile.map(lambda t: hashlib.sha256(("phase52" + t).encode()).hexdigest())
    candidates = candidates.sort_values("key").drop_duplicates("event_id")
    candidates["order"] = candidates.groupby("region").cumcount()
    dist = distances(d)
    for i in candidates.sort_values(["order", "key"]).index:
        if dist[i, taken].min() >= 10000:
            taken.append(i)
            if len(taken) == 55:
                break
    a = d.loc[taken, ["event_id", "tile", "region", "initial100"]].copy()
    assert len(a) == 55 and a.event_id.nunique() == 55
    assert sep.set_index("tile").loc[a.tile.iloc[31:], "nearest_m"].min() >= 10000
    a["panel"] = ["legacy"] * 31 + ["reserve"] * 24
    return a


def run(tile):
    torch.set_num_threads(1)
    case = make(tile, Predictor(ROOT))
    rows = []
    for mode in ["none", "both", "wide", "timed", "line", "portfolio", "sequence"]:
        s = dispatch(case, mode) if mode in ("none", "both", "sequence") else allocate(case, mode)
        for i in range(72):
            s.step(case.weather[int(i >= 36)])
        for h in (12, 24):
            if h == 24:
                for _ in range(72):
                    passive(s, case.weather[1])
            m = s.metrics()
            rows.append(
                dict(
                    tile=tile,
                    model=mode,
                    h=h,
                    choice=" ".join(f"{t}-{name}" for t, name in getattr(s, "choices", ())),
                    observed_min=m["contain_min"] or h * 60,
                    **m,
                )
            )
            if mode == "none":
                if h == 12:
                    uncontrolled = s.env.burned_or_burning_mask.copy()
            elif mode == "portfolio" and h == 12 and tile == "AZ3150111115820230701_0":
                np.savez_compressed(
                    OUT / "simulation.npz",
                    seed=case.scenario.initial_fire_mask,
                    none=uncontrolled,
                    result=s.env.burned_or_burning_mask,
                    line=s.env.interventions.firebreak_mask,
                    actions=np.array([(e["rows"][0], e["cols"][0]) for e in s.events]).reshape(-1, 2),
                )
    print(tile, flush=True)
    return rows


if __name__ == "__main__":
    t = time.perf_counter()
    d = panel()
    d = pd.concat(
        [d, pd.DataFrame({"tile": ["pocket", "breach", "veer", "corridor"], "panel": "fixture"})],
        ignore_index=True,
    )
    d.to_csv(OUT / "panel.csv", index=False)
    with ProcessPoolExecutor(3) as pool:
        data = list(pool.map(run, d.tile))
    df = pd.DataFrame(sum(data, [])).merge(d, on="tile")
    df["avoided"] = df.groupby(["tile", "h"]).burned_km2.transform("first") - df.burned_km2
    df.to_csv(OUT / "control.csv", index=False)
    prior = (
        pd.read_csv("reports/phase_5_1/dispatch.csv")
        .query("source=='held'")
        .rename(columns={"arm": "model", "case": "tile"})
    )
    prior.loc[prior.model == "top64", "model"] = "wide"
    prior = prior[prior.model.isin(["none", "both", "wide", "sequence"])]
    z = prior.merge(df, on=["tile", "model", "h"], suffixes=("_old", ""))
    assert len(z) == 31 * 2 * 4
    for k in CONTROL[:-1]:
        np.testing.assert_allclose(z[k], z[k + "_old"], atol=1e-7)
    print(len(z), "overlap matches", time.perf_counter() - t)
    print(
        df.query("h==12")
        .groupby(["panel", "model"])[["avoided", "violations", "line_m", "travel_km", "planner_s"]]
        .mean()
        .round(5)
        .to_string()
    )
