"""Gate 7: Matched generalized CONTAIN benchmark (14 synthetic + 10 PyroStack 2023 val incidents).

Compares ALL 7 required policies under identical fleet, Phase 2.1 CA engine, horizon=72,
interval=6, budget=220, seed=2026:
1. none
2. nearest_feasible
3. rolling (legacy MILP)
4. predictive_rollout_v1 (Phase 8.3)
5. generalized_fast (Phase 9)
6. generalized_marginal (Phase 9)
7. generalized_strategic (Phase 9)
"""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from fireline.contain.generalized import GeneralizedSimulation
from fireline.contain.navigation import Terrain
from fireline.contain.predictive import PredictiveConfig, PredictiveSimulation
from fireline.contain.scenarios import SYNTH, build as build_synth_case
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import Agent, LINE, RET, SPECS, WATER
from fireline.predictive.inputs import WX_KEYS, engines
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState, WildfireSimEnv

REP_DIR = Path("reports/phase_9")
SEED = 2026


def _build_pyrostack_2023_case(event_id: str, params: dict[str, Any]) -> tuple[WildfireSimEnv, Terrain, list[Agent], dict[str, int], list[WeatherState]]:
    p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{event_id}_g64x64_100m.npz"
    meta = p.with_suffix(".json")
    inc = _load_incident_for_sim(p, meta)
    sc = inc["scenario"]
    i0 = weather_index(inc["wx_ts"], inc["fire_ts"][0])
    wx = WeatherState(*(inc["wx_stack"][k][i0] for k in WX_KEYS))
    env = WildfireSimEnv(sc, engines(params)[1], seed=SEED)
    r, c = np.indices((64, 64))
    valid = np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    if sc.operational_valid_mask is not None:
        valid &= sc.operational_valid_mask
    roads = (r == 32) | (c == 32)
    water = sc.fuel_code_40 == 98
    blocked = np.zeros_like(valid)
    assets = np.zeros((64, 64), dtype=np.float32)
    assets[28:36, 28:36] = 1.0
    terrain = Terrain(sc.slope_deg, valid, roads, water, blocked, assets)
    fleet: list[Agent] = []
    for i, kind in enumerate(SPECS):
        ok = np.isfinite(terrain.cost(SPECS[kind], sc.initial_fire_mask))
        if not ok.any():
            continue
        # Place at reproducible edge staging cell closest to fire centroid
        pts = np.argwhere(ok)
        fy, fx = np.argwhere(sc.initial_fire_mask).mean(axis=0)
        d = np.hypot(pts[:, 0] - fy, pts[:, 1] - fx)
        # Choose moderate staging ring (~10–18 cells from front) matching legacy Phase 4 style
        cand = pts[(d >= 10) & (d <= 22)]
        pick = cand[(i * 7) % len(cand)] if len(cand) > 0 else pts[np.argmin(d)]
        fleet.append(Agent(f"{kind}-1", kind, (int(pick[0]), int(pick[1]))))
    depot = {LINE: 12, WATER: 8000, RET: 4000}
    return env, terrain, fleet, depot, [wx, wx]


def _run_policy(env, terrain, fleet, depot, wx_pair, policy: str, cfg: Settings) -> dict[str, Any]:
    wx_seq = [wx_pair[0]] * 36 + [wx_pair[1]] * 36
    t0 = perf_counter()
    if policy == "predictive_rollout_v1":
        sim = PredictiveSimulation(
            env, terrain, fleet, depot,
            mode="predictive_rollout_v1", cfg=cfg,
            pred=None, prevent=None, record=False,
            pred_cfg=PredictiveConfig(use_react=False, wall_time_cap_s=0.55),
        )
    elif policy in ("nearest_feasible", "generalized_fast", "generalized_marginal", "generalized_strategic"):
        sim = GeneralizedSimulation(
            env, terrain, fleet, depot,
            cfg=cfg, pred=None, prevent=None, record=False,
            generalized_mode=policy, pool_size=48, rollout_ticks=18, wall_time_cap_s=0.55,
        )
    else:
        sim = Simulation(env, terrain, fleet, depot, policy=policy, cfg=cfg, pred=None, prevent=None, record=False)

    for tick in range(cfg.horizon):
        wx = wx_seq[min(tick, len(wx_seq) - 1)]
        sim.step(wx)
        if sim.contained:
            break
    m = sim.metrics()
    m["wall_s"] = perf_counter() - t0
    m["mean_replan_ms"] = (
        float(np.mean(sim.replan_latencies_ms)) if hasattr(sim, "replan_latencies_ms") and sim.replan_latencies_ms else (1000.0 * m["planner_s"] / max(1, cfg.horizon // cfg.interval))
    )
    return m


def main() -> None:
    t0 = perf_counter()
    REP_DIR.mkdir(parents=True, exist_ok=True)
    obs_raw = json.loads((REP_DIR / "observability_eval_raw.json").read_text(encoding="utf-8"))
    val_ids = obs_raw["split_audit"]["val_ids"]
    params = {
        "aniso": {"rate": 0.005, "wind": 0.08},
        "iso": {"rate": 0.004},
        "grouped": {"rate": 0.2, "waf": 0.7, "grass": 0.25, "woody": 2.0},
    }

    policies = (
        "none",
        "nearest_feasible",
        "rolling",
        "predictive_rollout_v1",
        "generalized_fast",
        "generalized_marginal",
        "generalized_strategic",
    )
    cfg = Settings(horizon=72, interval=6, preview=18, margin=1, top=18, budget=220, timeout=0.3, confirm=3)

    rows: list[dict[str, Any]] = []
    # 1. Synthetic controls (14)
    print("=== CONTAIN BENCHMARK: 14 SYNTHETIC CONTROLS ===", flush=True)
    for name in SYNTH:
        case = build_synth_case(name, None, cfg)
        base_env = case.start("aniso", "none").env
        base_b = None
        for pol in policies:
            m = _run_policy(base_env, case.terrain, case.fleet, case.depot, case.weather, pol, cfg)
            if pol == "none":
                base_b = m["burned_km2"]
            rows.append({
                "cohort": "synthetic_14",
                "scenario_id": name,
                "policy": pol,
                "burned_km2": m["burned_km2"],
                "avoided_km2": float((base_b or m["burned_km2"]) - m["burned_km2"]),
                "contained": m["contained"],
                "escape": m["escape"],
                "violations": m["violations"],
                "tasks": m["tasks"],
                "completion": m["completion"],
                "travel_km": m["travel_km"],
                "utilisation": m["utilisation"],
                "mean_replan_ms": m["mean_replan_ms"],
                "wall_s": m["wall_s"],
            })

    # 2. Disjoint PyroStack 2023 wildfire_only dev cohort
    print("=== CONTAIN BENCHMARK: PYROSTACK 2023 DISJOINT VAL ===", flush=True)
    for eid in val_ids:
        env, terrain, fleet, depot, wx_pair = _build_pyrostack_2023_case(eid, params)
        base_b = None
        for pol in policies:
            m = _run_policy(env, terrain, fleet, depot, wx_pair, pol, cfg)
            if pol == "none":
                base_b = m["burned_km2"]
            rows.append({
                "cohort": "pyrostack_2023_val",
                "scenario_id": eid,
                "policy": pol,
                "burned_km2": m["burned_km2"],
                "avoided_km2": float((base_b or m["burned_km2"]) - m["burned_km2"]),
                "contained": m["contained"],
                "escape": m["escape"],
                "violations": m["violations"],
                "tasks": m["tasks"],
                "completion": m["completion"],
                "travel_km": m["travel_km"],
                "utilisation": m["utilisation"],
                "mean_replan_ms": m["mean_replan_ms"],
                "wall_s": m["wall_s"],
            })

    df = pd.DataFrame(rows)
    df.to_csv(REP_DIR / "MATCHED_CONTAINMENT_RESULTS.csv", index=False)

    summary: dict[str, Any] = {}
    for coh in ("synthetic_14", "pyrostack_2023_val"):
        sub = df[df["cohort"] == coh]
        summary[coh] = {}
        print(f"\n--- {coh} (n={sub['scenario_id'].nunique()}) ---", flush=True)
        roll_map = sub[sub["policy"] == "rolling"].set_index("scenario_id")["burned_km2"]
        for pol in policies:
            ps = sub[sub["policy"] == pol].set_index("scenario_id")
            delta_roll = (ps["burned_km2"] - roll_map).to_numpy()
            rng_b = np.random.default_rng(SEED)
            boot = rng_b.choice(delta_roll, size=(2000, len(delta_roll)), replace=True).mean(axis=1)
            entry = {
                "n_incidents": int(len(ps)),
                "mean_burned_km2": float(ps["burned_km2"].mean()),
                "mean_avoided_km2": float(ps["avoided_km2"].mean()),
                "delta_vs_rolling_km2": float(delta_roll.mean()),
                "delta_vs_rolling_ci95": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))],
                "wins_vs_rolling": int((delta_roll < -1e-9).sum()),
                "losses_vs_rolling": int((delta_roll > 1e-9).sum()),
                "contained_count": int(ps["contained"].sum()),
                "violations_sum": int(ps["violations"].sum()),
                "mean_replan_ms": float(ps["mean_replan_ms"].mean()),
            }
            summary[coh][pol] = entry
            print(
                f"  {pol:24s}: burned={entry['mean_burned_km2']:.4f} avoid={entry['mean_avoided_km2']:.4f} "
                f"d_roll={entry['delta_vs_rolling_km2']:+.4f} CI=[{entry['delta_vs_rolling_ci95'][0]:+.4f},{entry['delta_vs_rolling_ci95'][1]:+.4f}] "
                f"W/L={entry['wins_vs_rolling']}/{entry['losses_vs_rolling']} cont={entry['contained_count']}/{entry['n_incidents']} "
                f"viol={entry['violations_sum']} ms={entry['mean_replan_ms']:.1f}",
                flush=True,
            )

    (REP_DIR / "contain_eval_raw.json").write_text(json.dumps({"summary": summary, "wall_s": perf_counter() - t0}, indent=2), encoding="utf-8")
    print(f"\nSaved {REP_DIR / 'MATCHED_CONTAINMENT_RESULTS.csv'} and contain_eval_raw.json ({perf_counter()-t0:.1f}s)")


if __name__ == "__main__":
    main()
