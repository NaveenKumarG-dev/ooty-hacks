"""Reproduce the original 12 h active window. Extend only the observation time."""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from time import perf_counter
import numpy as np, pandas as pd, torch
from scipy.ndimage import distance_transform_edt
from fireline.selection.dispatch import Linked, Sequence, passive, perimeter, joins
from fireline.refinement.control import Guarded, edge_audit
from fireline.contain.scenarios import Agent, HIST, ROOT, Predictor, LINE
from fireline.react.models import NEIGHBORS_16
from scripts.p5_control import make

OUT = Path("reports/phase_5_1")
CORE = "none static greedy hungarian rolling both guarded linked sequence".split()
SENS = "budget110 budget440 delayed distant no_refill lines_only twin slow_build top64".split()


def start(case, arm):
    policy = arm if arm in CORE[:5] else "rolling"
    if arm in ("sealed", "gap"):
        policy = "none"
    base = case.start("aniso", policy)
    if arm in ("sealed", "gap"):
        r, c = np.where(perimeter(base.env))
        n = len(r) - int(arm == "gap")
        if n > 0:
            base.env.apply_intervention(LINE, r[:n], c[:n])
        return base
    if arm in CORE[:5]:
        return base
    if arm != "guarded" and base.pred is not None:
        base.pred = replace(base.pred, uncertainty=np.zeros_like(base.pred.uncertainty))
    fleet = []
    for a in case.fleet:
        if arm == "lines_only" and a.spec.action != LINE:
            continue
        spec = a.spec
        if arm == "slow_build" and spec.action == LINE:
            spec = replace(spec, work=spec.work * 2)
        pos = a.base
        if arm == "distant":
            dist = distance_transform_edt(~base.env.burned_or_burning_mask)
            pos = tuple(
                map(
                    int,
                    np.unravel_index(np.argmax(np.where(np.isfinite(base.cost(a)), dist, -1)), dist.shape),
                )
            )
        for i in range(2 if arm == "twin" else 1):
            fleet.append(Agent(a.id + ("-2" if i else ""), a.kind, pos, spec))
    cfg = replace(
        base.cfg,
        top=64 if arm == "top64" else base.cfg.top,
        budget={"budget110": 110, "budget440": 440}.get(arm, base.cfg.budget),
    )
    cls = {"sequence": Sequence, "guarded": Guarded}.get(arm, Linked)
    sim = cls(
        base.env,
        base.map,
        fleet,
        {} if arm == "no_refill" else base.depot,
        policy,
        cfg,
        base.pred,
        base.prevent,
        False,
    )
    sim.linked = arm in ("sequence", "linked")
    sim.delay = 6 if arm == "delayed" else 0
    return sim


def edges(env):
    k, r, c = np.where(env.cell_progress > 0)
    if len(k) == 0:
        return 0
    dr, dc = np.asarray(NEIGHBORS_16, dtype=float)[k, :2].astype(int).T
    y, x = r + dr, c + dc
    ok = (y >= 0) & (x >= 0) & (y < 64) & (x < 64)
    return int(((env.state[r[ok], c[ok]] != 1) & (env.state[y[ok], x[ok]] == 0)).sum())


def run(tile):
    torch.set_num_threads(1)
    if tile.startswith("size"):
        from fireline.contain.scenarios import build

        case = build("wind", None)
        r, c = np.indices((64, 64))
        seed = np.maximum(abs(r - 32), abs(c - 32)) <= int(tile[-1])
        case.scenario = replace(case.scenario, initial_fire_mask=seed)
        case.prevent = case.prediction = None
    else:
        case = make(tile, Predictor(ROOT))
    source = "held" if tile.endswith(("_0", "_1")) else "train" if tile in HIST else "synthetic"
    if tile.startswith("size"):
        source = "size"
    rows = []
    init = case.start("aniso", "none").env
    ring = perimeter(init)
    for arm in CORE + (SENS + ["sealed", "gap"] if source == "held" else []):
        sim = start(case, arm)
        line_access = np.zeros_like(ring)
        for a in sim.units.values():
            if a.spec.action == LINE:
                line_access |= np.isfinite(sim.cost(a))
        for i in range(72):
            sim.step(case.weather[int(i >= 36)])
        for h in (12, 24, 48):
            if h != 12:
                for _ in range(h * 3):
                    passive(sim, case.weather[-1])
            env = sim.env
            m = sim.metrics()
            pending, blocked = edge_audit(env)
            if arm == "none":
                if h == 12:
                    untreated = env.arrival_time_min.copy()
                if tile == "AZ3150111115820230701_0" and h == 12:
                    np.savez_compressed(
                        OUT / "reference_fire.npz",
                        seed=init.burned_or_burning_mask,
                        none=env.burned_or_burning_mask,
                    )
            if tile == "AZ3150111115820230701_0" and arm == "sequence" and h == 12:
                np.savez_compressed(
                    OUT / "sequence_fire.npz",
                    fire=env.burned_or_burning_mask,
                    line=env.interventions.firebreak_mask,
                    points=np.array([[e["rows"][0], e["cols"][0]] for e in sim.events]).reshape(-1, 2),
                )
            onset = [e["step_index"] * 10 for e in sim.events]
            rows.append(
                dict(
                    case=tile,
                    source=source,
                    arm=arm,
                    h=h,
                    initial=sim.initial_cells,
                    ring=ring.sum(),
                    accessible=(ring & line_access).sum(),
                    fleet=len(sim.units),
                    stock=sim.initial[LINE],
                    first=min(onset, default=None),
                    applied=len(onset),
                    intercepted=sum(untreated[e["rows"][0], e["cols"][0]] <= 720 for e in sim.events),
                    exhausted=sum(a.stock < a.spec.dose for a in sim.units.values()),
                    linked_cells=(env.interventions.firebreak_mask & (joins(env, {}) > 0)).sum(),
                    open_front=perimeter(env).sum(),
                    active=(env.state == 1).sum(),
                    pending=pending,
                    blocked=blocked,
                    spent=edges(env),
                    water_peak=env.interventions.water_moisture_bonus_pct.max(),
                    retardant_peak=1 - env.interventions.retardant_damping.min(),
                    observed_min=m["contain_min"] or h * 60,
                    **m,
                )
            )
    print(tile, flush=True)
    return rows


if __name__ == "__main__":
    now = perf_counter()
    ref = pd.concat([pd.read_csv(f"reports/phase_5/control{s}.csv") for s in ("", "_extra")]).query(
        "source=='held'"
    )
    panel = ref["case"].unique().tolist()
    assert len(panel) == 31 and all(t.split("_")[0][-8:-4] == "2023" for t in panel)
    with ProcessPoolExecutor(3) as pool:
        pieces = []
        for rows in pool.map(
            run, panel + ["breach", "veer", "pocket", "corridor", *HIST, "size0", "size1", "size2"]
        ):
            pieces.extend(rows)
    d = pd.DataFrame(pieces)
    d["avoided"] = d.groupby(["case", "h"]).burned_km2.transform("first") - d.burned_km2
    d.to_csv(OUT / "dispatch.csv", index=False)
    a = (
        d.query("source=='held'")
        .replace({"arm": {"rolling": "both_u"}})
        .merge(ref, on=["case", "arm", "h"], suffixes=("", "_old"))
    )
    assert len(a[a.h == 24]) == 93
    for k in [
        "contained",
        "escape",
        "pending",
        "blocked",
        "burned_km2",
        "asset_km2",
        "line_m",
        "water_l",
        "retardant_l",
        "travel_km",
        "violations",
    ]:
        np.testing.assert_allclose(a[k], a[k + "_old"], atol=1e-8)
    print(len(a), "historical matches", perf_counter() - now, "seconds")
