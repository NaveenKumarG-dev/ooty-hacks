"""Independent 2023 panel selected from issue features. No outcome-based case selection."""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import time, json, hashlib, sys

EXTRA = "--extra" in sys.argv
import numpy as np, pandas as pd, torch
from fireline.refinement.control import Guarded, edge_audit
from fireline.contain.scenarios import HIST, SPECS, Agent, Settings, Case, ROOT, Predictor, build
from fireline.predictive import environmental_vulnerability
from scripts.p5_physics import load, OUT, V1, PARAM


def select():
    d = (
        pd.read_csv("reports/phase_3/samples.csv")
        .query("year==2023 and cohort=='wildfire_only' and h==12")
        .drop_duplicates("event_id")
    )
    rows = []
    for row in d.itertuples():
        with np.load(V1 / (row.tile + ".npz")) as z:
            x = z["x"][0]
        mask = x[0] > 0
        fuel = np.argmax([x[j][mask].mean() for j in (8, 9, 10)] + [0.1])
        rows.append(
            dict(
                tile=row.tile,
                fuel=["grass", "shrub", "timber", "other"][fuel],
                size=row.initial100,
                wind=float(8 * np.hypot(x[12], x[13]).mean()),
            )
        )
    df = pd.DataFrame(rows)
    df["large"] = df["size"] > df["size"].median()
    df["windy"] = df.wind > df.wind.median()
    panel = df.sort_values("tile").drop_duplicates(["fuel", "large", "windy"])
    if EXTRA:
        remaining = df[~df.tile.isin(panel.tile)].copy()
        remaining["key"] = remaining.tile.map(lambda k: hashlib.sha256(k.encode()).hexdigest())
        panel = remaining.sort_values("key").groupby(["fuel", "large", "windy"]).head(2)
    panel.to_csv(OUT / ("control_extra_cases.csv" if EXTRA else "control_cases.csv"), index=False)
    return panel.tile.tolist()


def make(tile, engine):
    if tile in HIST or tile in ["breach", "veer", "pocket", "corridor"]:
        return build(tile, engine)
    sc, w, p = load(tile)
    with np.load(p) as z:
        meta = json.loads(p.with_suffix(".json").read_text())
        frp = np.nan_to_num(z["fire_data"][0, meta["fire_channels"].index("frp_w_m2")])
    template = build("assets", None)
    t = template.terrain
    t.valid = sc.operational_valid_mask.copy() & np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    t.slope = sc.slope_deg
    t.water = sc.fuel_code_40 == 98
    r, c = np.indices((64, 64))
    agents = []
    for i, (kind, s) in enumerate(SPECS.items()):
        ok = np.isfinite(t.cost(s, sc.initial_fire_mask))
        if ok.any():
            pos = np.unravel_index(
                np.argmin(np.where(ok, (r - 36) ** 2 + (c - 28 - i) ** 2, np.inf)), ok.shape
            )
            agents.append(Agent(kind, kind, tuple(map(int, pos))))
    # Uniform temperature and rain ranks cancel. No false observation of a local rainfall gradient.
    neutral = np.zeros((64, 64))
    prev = environmental_vulnerability(
        fuel_model_40=sc.fuel_code_40,
        slope_deg=sc.slope_deg,
        dead_fm_1h_pct=w.dead_fm_1h_pct,
        wind_speed_ms=w.wind_speed_ms,
        temperature_c=neutral,
        precipitation_24h_mm=neutral,
        valid_mask=t.valid,
    ).relative_percentile
    return Case(
        tile, sc, t, agents, template.depot, [w, w], engine.predict(sc, w, frp, 12), prev, Settings(), PARAM
    )


def run(tile):
    torch.set_num_threads(1)
    case = make(tile, Predictor(ROOT))
    held = tile.endswith(("_0", "_1"))
    rows = []
    for name in (
        ["none", "physics", "prevent", "react", "react_u", "both", "both_u", "guarded"]
        if held
        else ["none", "both_u", "guarded"]
    ):
        sim = case.start("aniso", "none" if name == "none" else "rolling")
        if name == "guarded":
            sim = Guarded(
                sim.env,
                sim.map,
                list(sim.units.values()),
                sim.depot,
                "rolling",
                sim.cfg,
                sim.pred,
                sim.prevent,
                False,
            )
        if name in ("physics", "prevent"):
            sim.pred = None
        if name in ("physics", "react", "react_u"):
            sim.prevent = None
        if name in ("both", "react"):
            sim.pred = replace(sim.pred, uncertainty=np.zeros_like(sim.pred.uncertainty))
        for i in range(72):
            sim.step(case.weather[int(i >= 36)])
        for h in (12, 24):
            if h == 24:
                if name not in ("none", "both_u", "guarded"):
                    continue
                # Passive follow-up. No new dispatch or treatment after the shared 12 h intervention window.
                for _ in range(72):
                    sim.env.step(case.weather[-1])
                    from fireline.contain.simulation import settled

                    sim.streak = sim.streak + 1 if settled(sim.env) else 0
                    if sim.streak >= sim.cfg.confirm and sim.contained is None:
                        sim.contained = sim.now
            pending, blocked = edge_audit(sim.env)
            m = sim.metrics()
            rows.append(
                dict(
                    case=tile,
                    source="held" if held else "train" if tile in HIST else "synthetic",
                    arm=name,
                    h=h,
                    pending=pending,
                    blocked=blocked,
                    no_active=int(not (sim.env.state == 1).any()),
                    **{
                        k: m[k]
                        for k in [
                            "burned_km2",
                            "asset_km2",
                            "contained",
                            "contain_min",
                            "escape",
                            "water_l",
                            "retardant_l",
                            "line_m",
                            "travel_km",
                            "violations",
                            "planner_s",
                        ]
                    },
                )
            )
    print(tile, flush=True)
    return rows


if __name__ == "__main__":
    start = time.time()
    panel = select()
    with ProcessPoolExecutor(3) as pool:
        data = list(
            pool.map(run, panel if EXTRA else ["breach", "veer", "pocket", "corridor", *HIST, *panel])
        )
    df = pd.DataFrame(sum(data, []))
    df["avoided"] = df.groupby(["case", "h"]).burned_km2.transform("first") - df.burned_km2
    df.to_csv(OUT / ("control_extra.csv" if EXTRA else "control.csv"), index=False)
    print(df.groupby(["source", "h", "arm"])[["avoided", "contained", "violations"]].mean())
    print(time.time() - start)
