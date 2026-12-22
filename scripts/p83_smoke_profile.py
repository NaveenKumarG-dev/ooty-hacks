"""Smoke test and runtime profiler for Phase 8.3 modules (dev fixtures only)."""

from __future__ import annotations

from copy import deepcopy
from time import perf_counter

import numpy as np

from fireline.contain.capabilities import EXTENDED_PROFILES, build_synthetic_facilities
from fireline.contain.feasibility import assess_feasibility
from fireline.contain.logistics import LogisticsSimulation, SupportAgent
from fireline.contain.predictive import (
    PredictiveLogisticsSimulation,
    PredictiveSimulation,
    fast_clone_sim,
    make_predictive_config,
)
from fireline.contain.scenarios import build
from fireline.contain.simulation import Settings
from fireline.contain.units import Agent, LINE, RET, SPECS, WATER
from fireline.predictive import Predictor


def main() -> None:
    pred = Predictor("artifacts/models/phase3_v1")
    for name in ("wind", "veer", "clusters", "inaccessible", "AZ3326110999720190625"):
        case = build(name, pred, Settings())
        wx = case.weather[0]

        # 1. Verify fast_clone_sim == deepcopy equivalence.
        base_sim = case.start("aniso", "rolling", record=False)
        base_sim.step(wx)
        t0 = perf_counter()
        c_deep = deepcopy(base_sim)
        dt_deep = (perf_counter() - t0) * 1000
        t0 = perf_counter()
        c_fast = fast_clone_sim(base_sim)
        dt_fast = (perf_counter() - t0) * 1000
        for _ in range(18):
            c_deep.step(wx)
            c_fast.step(wx)
        assert np.array_equal(c_deep.env.arrival_time_min, c_fast.env.arrival_time_min), "Clone mismatch!"
        assert c_deep.metrics()["burned_km2"] == c_fast.metrics()["burned_km2"], "Burn mismatch!"

        # 2. Compare none vs rolling vs scheduler_v1 vs predictive_rollout_v1 (legacy fleet).
        results = {}
        for pol in ("none", "rolling", "scheduler_v1", "predictive_rollout_no_react", "predictive_rollout_v1", "predictive_robust_v1"):
            t0 = perf_counter()
            if pol in ("none", "rolling"):
                sim = case.start("aniso", pol, record=False)
            else:
                src = case.start("aniso", "rolling", record=False)
                sim = PredictiveSimulation(
                    src.env, src.map, list(src.units.values()), src.depot,
                    mode=pol, cfg=src.cfg, pred=src.pred, prevent=src.prevent, record=False,
                )
            for i in range(case.settings.horizon):
                sim.step(case.weather[int(i >= case.settings.horizon // 2)])
            wall = (perf_counter() - t0) * 1000
            m = sim.metrics()
            results[pol] = (m["burned_km2"], m["contained"], m["violations"], wall, m.get("selected_candidates", {}))

        print(f"\n[{name}] clone deep={dt_deep:.2f}ms fast={dt_fast:.2f}ms (speedup={dt_deep/max(dt_fast,1e-6):.1f}x)")
        b0 = results["none"][0]
        for pol, (b, c, v, w, sc) in results.items():
            print(f"  {pol:27s} burned={b:.3f} avoid={b0-b:.3f} cont={c} viol={v} wall={w:6.0f}ms picks={sc}")

        # 3. Smoke test LogisticsSimulation with water_tender + facilities + conservation.
        src = case.start("aniso", "rolling", record=False)
        staging = src.units["hand_crew-1"].base
        facs = build_synthetic_facilities(src.map, src.depot, staging, src.env.scenario.initial_fire_mask)
        ext_fleet = list(src.units.values()) + [SupportAgent("water_tender-1", "water_tender", staging, EXTENDED_PROFILES["water_tender"])]
        lsim = PredictiveLogisticsSimulation(
            src.env, src.map, ext_fleet, facs,
            mode="predictive_rollout_v1", cfg=src.cfg, pred=src.pred, prevent=src.prevent, record=False,
        )
        t0 = perf_counter()
        for i in range(case.settings.horizon):
            lsim.step(case.weather[int(i >= case.settings.horizon // 2)])
        lwall = (perf_counter() - t0) * 1000
        lm = lsim.metrics()
        audit = lsim.verify_conservation()
        feas = assess_feasibility(lsim)
        print(
            f"  {'ext_logistics+pred_rollout':27s} burned={lm['burned_km2']:.3f} avoid={b0-lm['burned_km2']:.3f} "
            f"cont={lm['contained']} viol={lm['violations']} wall={lwall:6.0f}ms "
            f"q_wait={lm['queue_wait_ticks']} transfers={lm['transfers_completed']} ({lm['water_transferred_l']}L) "
            f"wind_hold={lm['wind_hold_ticks']} rest={lm['endurance_rest_ticks']} cons_ok={audit['ok']} feas={feas.status}"
        )


if __name__ == "__main__":
    main()
