"""Comprehensive matched Phase 8.3 benchmark runner (Tracks A, B, C, D).

Strictly excludes locked 2024 holdout and Phase 8.1 D20 incidents.
Uses approved 2019 train + 2023 val wildfire_only starts (SHA-256 verified) plus synthetic controls.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from fireline.contain.capabilities import EXTENDED_PROFILES, build_synthetic_facilities
from fireline.contain.feasibility import assess_feasibility
from fireline.contain.logistics import LogisticsSimulation, SupportAgent
from fireline.contain.navigation import Terrain
from fireline.contain.predictive import (
    PredictiveLogisticsSimulation,
    PredictiveSimulation,
    make_predictive_config,
)
from fireline.contain.scenarios import Case, build as build_synth
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import Agent, LINE, RET, SPECS, State, WATER
from fireline.predictive import Predictor, environmental_vulnerability
from fireline.predictive.inputs import WX_KEYS, engines
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState, WildfireSimEnv

OUT_DIR = Path("reports/phase_8_3")
MODEL_ROOT = Path("artifacts/models/phase3_v1")
MANIFEST_PATH = OUT_DIR / "DATASET_AND_COHORT_MANIFEST.json"
INPUTS_CSV = Path("reports/phase_2_1/inputs.csv")
D20_PANEL = Path("reports/phase_8_1/contain_panel_2014.csv")


def _field(v: float) -> np.ndarray:
    return np.full((64, 64), v, dtype=np.float32)


def load_historical_case(
    event_id: str,
    inputs_df: pd.DataFrame,
    d20_ids: set[str],
    models: Predictor,
    params: dict[str, Any],
    settings: Settings,
) -> Case:
    if "2024" in event_id or event_id in d20_ids:
        raise RuntimeError(f"Blocked holdout/D20 incident requested: {event_id}")
    row = inputs_df.loc[event_id]
    if int(row["year"]) not in (2019, 2023) or str(row["cohort"]) != "wildfire_only":
        raise RuntimeError(f"Unauthorized cohort/year for {event_id}")
    npz_path = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{event_id}_g64x64_100m.npz"
    meta_path = npz_path.with_suffix(".json")
    for path, expected in ((npz_path, row["npz_sha256"]), (meta_path, row["sidecar_sha256"])):
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"Checksum mismatch for {path}")
    inc = _load_incident_for_sim(npz_path, meta_path)
    idx = weather_index(inc["wx_ts"], inc["fire_ts"][0])
    wx = WeatherState(*(inc["wx_stack"][k][idx] for k in WX_KEYS))
    with np.load(npz_path) as z:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        frp = np.nan_to_num(z["fire_data"][0, meta["fire_channels"].index("frp_w_m2")])
    sc = inc["scenario"]
    r, c = np.indices((64, 64))
    valid = np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    if sc.operational_valid_mask is not None:
        valid &= sc.operational_valid_mask
    assets = _field(0.0)
    assets[29:36, 34:41] = 1.0
    roads = (r == 36) | (c == 28)
    water = sc.fuel_code_40 == 98
    blocked = np.zeros_like(valid)
    terrain = Terrain(sc.slope_deg, valid, roads, water, blocked, assets)
    fleet: list[Agent] = []
    for i, kind in enumerate(SPECS):
        ok = np.isfinite(terrain.cost(SPECS[kind], sc.initial_fire_mask))
        if not ok.any():
            continue
        pos = np.unravel_index(np.argmin(np.where(ok, (r - 36) ** 2 + (c - 28 - i) ** 2, np.inf)), r.shape)
        fleet.append(Agent(f"{kind}-1", kind, tuple(map(int, pos))))
    depot = {LINE: 12, WATER: 8000, RET: 4000}
    pred = models.predict(sc, wx, frp, hours=12)
    return Case(event_id, sc, terrain, fleet, depot, [wx, wx], pred, None, settings, params)


def _run_sim(
    sim: Simulation,
    weather_fn: Any,
    horizon: int,
    case_name: str,
) -> tuple[dict[str, Any], list[float], dict[str, Any]]:
    t0 = perf_counter()
    series: list[float] = [float(sim.env.burned_or_burning_mask.sum()) * 0.01]
    for step in range(horizon):
        if case_name == "outage" and step == 14 and "dozer-1" in sim.units:
            sim.unavailable("dozer-1")
        sim.step(weather_fn(step))
        if (step + 1) % 6 == 0 or step == horizon - 1:
            series.append(float(sim.env.burned_or_burning_mask.sum()) * 0.01)
    wall_s = perf_counter() - t0
    m = sim.metrics()
    m["wall_s"] = wall_s
    feas = assess_feasibility(sim)
    m["feasibility_status"] = feas.status
    m["capacity_ratio"] = feas.capacity_ratio
    m["closure_possible"] = int(feas.closure_possible_in_screening)
    m["certified_infeasible"] = int(feas.is_certified_infeasible)
    m["selected_candidates_json"] = json.dumps(m.pop("selected_candidates", {}))
    m.pop("lifecycle_counts", None)
    # Capture predicted vs realized delta summary for predictive planners.
    dlog = getattr(sim, "decision_log", [])
    pred_vals = [d.get("predicted_new_burned_km2") for d in dlog if d.get("predicted_new_burned_km2") is not None]
    m["mean_predicted_window_new_km2"] = float(np.mean(pred_vals)) if pred_vals else None
    m["conservation_ok"] = int(sim.verify_conservation()["ok"]) if isinstance(sim, LogisticsSimulation) else 1
    return m, series, feas.to_dict()


def _make_legacy_sim(case: Case, policy: str, record: bool = False) -> Simulation:
    src = case.start("aniso", "none" if policy == "none" else "rolling", record=record)
    if policy in ("none", "rolling", "physics_only", "greedy", "hungarian", "milp"):
        return case.start("aniso", policy, record=record)
    pred_cfg = make_predictive_config(policy, wall_time_cap_s=0.75, rollout_horizon_ticks=18)
    return PredictiveSimulation(
        src.env,
        src.map,
        list(src.units.values()),
        src.depot,
        mode=policy,
        cfg=src.cfg,
        pred=src.pred,
        prevent=src.prevent,
        record=record,
        pred_cfg=pred_cfg,
    )


def _make_logistics_sim(
    case: Case,
    policy: str,
    *,
    with_tender: bool = False,
    extra_tender_water: bool = False,
    record: bool = False,
) -> LogisticsSimulation:
    src = case.start("aniso", "rolling", record=record)
    if not src.units:
        staging = (36, 28)
    else:
        staging = next(iter(src.units.values())).base
    depot = dict(src.depot)
    tender_stock = EXTENDED_PROFILES["water_tender"].payload_capacity
    if with_tender and not extra_tender_water:
        # Budget-neutral mobile split: draw tender fill from existing depot/onboard pool so total water is matched!
        draw = min(depot.get(WATER, 0), tender_stock)
        depot[WATER] = depot.get(WATER, 0) - draw
        tender_init_stock = draw
    else:
        tender_init_stock = tender_stock if with_tender else 0
    facs = build_synthetic_facilities(src.map, depot, staging, src.env.scenario.initial_fire_mask)
    fleet = list(src.units.values())
    if with_tender:
        wt_prof = EXTENDED_PROFILES["water_tender"]
        wt_ok = np.isfinite(src.map.cost(wt_prof.to_spec(), src.env.scenario.initial_fire_mask))
        if wt_ok.any():
            rr, cc = np.indices((64, 64))
            d2 = np.where(wt_ok, (rr - staging[0]) ** 2 + (cc - staging[1]) ** 2, np.inf)
            wt_pos = tuple(map(int, np.unravel_index(int(np.argmin(d2)), wt_ok.shape)))
            t_agent = SupportAgent("water_tender-1", "water_tender", wt_pos, wt_prof)
            t_agent.stock = int(tender_init_stock)
            fleet.append(t_agent)
        else:
            # No traversable <=18 deg cell exists for water tender on this steep tile; return depleted stock to depot.
            depot[WATER] = depot.get(WATER, 0) + (0 if extra_tender_water else int(tender_init_stock))
            facs = build_synthetic_facilities(src.map, depot, staging, src.env.scenario.initial_fire_mask)
    if policy == "rolling":
        return LogisticsSimulation(
            src.env, src.map, fleet, facs, policy="rolling", cfg=src.cfg, pred=src.pred, prevent=src.prevent, record=record
        )
    pred_cfg = make_predictive_config(policy, wall_time_cap_s=0.75, rollout_horizon_ticks=18)
    return PredictiveLogisticsSimulation(
        src.env,
        src.map,
        fleet,
        facs,
        mode=policy,
        cfg=src.cfg,
        pred=src.pred,
        prevent=src.prevent,
        record=record,
        pred_cfg=pred_cfg,
    )


def _perturbed_weather(wx: WeatherState, ws_mult: float, wd_delta: float, m1_delta: float) -> WeatherState:
    return WeatherState(
        wind_speed_ms=np.clip(wx.wind_speed_ms.astype(np.float32) * ws_mult, 0.0, 50.0),
        wind_dir_from_deg=np.mod(wx.wind_dir_from_deg.astype(np.float32) + wd_delta, 360.0),
        dead_fm_1h_pct=np.clip(wx.dead_fm_1h_pct.astype(np.float32) + m1_delta, 1.0, 100.0),
        dead_fm_10h_pct=wx.dead_fm_10h_pct,
        dead_fm_100h_pct=wx.dead_fm_100h_pct,
        live_herb_fm_pct=wx.live_herb_fm_pct,
        live_woody_fm_pct=wx.live_woody_fm_pct,
        temperature_c=wx.temperature_c,
    )


_W_PRED: Predictor | None = None
_W_INPUTS: pd.DataFrame | None = None
_W_D20: set[str] | None = None
_W_PARAMS: dict[str, Any] | None = None


def _init_worker() -> None:
    global _W_PRED, _W_INPUTS, _W_D20, _W_PARAMS
    import torch

    torch.set_num_threads(1)
    _W_PRED = Predictor(MODEL_ROOT)
    _W_INPUTS = pd.read_csv(INPUTS_CSV).set_index("event_id")
    _W_D20 = set(pd.read_csv(D20_PANEL)["event_id"])
    _W_PARAMS = json.loads(Path("reports/phase_3/training.json").read_text(encoding="utf-8"))["config"]["physics"]


def _run_case_bundle(job: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    assert _W_PRED is not None and _W_INPUTS is not None and _W_D20 is not None and _W_PARAMS is not None
    name = job["name"]
    cohort = job["cohort"]
    settings = Settings()
    case = (
        build_synth(name, _W_PRED, settings)
        if cohort == "synthetic"
        else load_historical_case(name, _W_INPUTS, _W_D20, _W_PRED, _W_PARAMS, settings)
    )
    wx_fn = lambda s, c=case: c.weather[int(s >= c.settings.horizon // 2)]
    rows: list[dict[str, Any]] = []
    trajs: list[dict[str, Any]] = []
    base_burned = 0.0

    for pol in job["track_a_policies"]:
        sim = _make_legacy_sim(case, pol)
        m, series, _ = _run_sim(sim, wx_fn, case.settings.horizon, name)
        if pol == "none":
            base_burned = m["burned_km2"]
        avoided = float(base_burned - m["burned_km2"])
        red_pct = (100.0 * avoided / base_burned) if base_burned > 0 else 0.0
        rows.append(
            {
                "track": "A_matched_legacy",
                "cohort": cohort,
                "scenario": name,
                "policy": pol,
                "fleet_config": "legacy_5unit",
                "avoided_km2": avoided,
                "reduction_pct": red_pct,
                **m,
            }
        )
        trajs.append(
            {"track": "A_matched_legacy", "cohort": cohort, "scenario": name, "policy": pol, "series_km2": series}
        )

    if job["run_mcts"]:
        sim = _make_legacy_sim(case, "predictive_mcts_v1")
        m, _, _ = _run_sim(sim, wx_fn, case.settings.horizon, name)
        avoided = float(base_burned - m["burned_km2"])
        red_pct = (100.0 * avoided / base_burned) if base_burned > 0 else 0.0
        rows.append(
            {
                "track": "A_mcts_subset",
                "cohort": cohort,
                "scenario": name,
                "policy": "predictive_mcts_v1",
                "fleet_config": "legacy_5unit",
                "avoided_km2": avoided,
                "reduction_pct": red_pct,
                **m,
            }
        )

    if job["run_track_b"]:
        for cfg_name, wt, extra in (
            ("L1_ext_constraints_5unit", False, False),
            ("L2_ext_tender_budget_neutral", True, False),
            ("L3_ext_tender_plus_12kL", True, True),
        ):
            for pol in ("rolling", "predictive_rollout_v1"):
                if wt and "engine-1" not in {a.id for a in case.fleet}:
                    continue
                if wt and not case.depot and not extra:
                    continue
                sim = _make_logistics_sim(case, pol, with_tender=wt, extra_tender_water=extra)
                m, _, _ = _run_sim(sim, wx_fn, case.settings.horizon, name)
                avoided = float(base_burned - m["burned_km2"])
                red_pct = (100.0 * avoided / base_burned) if base_burned > 0 else 0.0
                rows.append(
                    {
                        "track": "B_logistics_ablation",
                        "cohort": cohort,
                        "scenario": name,
                        "policy": pol,
                        "fleet_config": cfg_name,
                        "avoided_km2": avoided,
                        "reduction_pct": red_pct,
                        **m,
                    }
                )

    if job["run_track_c"]:
        gust_wx = _perturbed_weather(case.weather[0], 1.30, 30.0, -2.0)
        g_fn = lambda s, c=case, g=gust_wx: c.weather[0] if s < 24 else g
        g_base = 0.0
        for pol in ("none", "rolling", "predictive_rollout_v1", "predictive_robust_v1"):
            sim = _make_legacy_sim(case, pol)
            m, _, _ = _run_sim(sim, g_fn, case.settings.horizon, name)
            if pol == "none":
                g_base = m["burned_km2"]
            avoided = float(g_base - m["burned_km2"])
            red_pct = (100.0 * avoided / g_base) if g_base > 0 else 0.0
            rows.append(
                {
                    "track": "C_weather_stress",
                    "cohort": cohort,
                    "scenario": name,
                    "policy": pol,
                    "fleet_config": "legacy_5unit_unannounced_gust",
                    "avoided_km2": avoided,
                    "reduction_pct": red_pct,
                    **m,
                }
            )

    if job["run_track_d"]:
        for label, mult, line_work_delta in (("low_0.6x", 0.6, 1), ("nom_1.0x", 1.0, 0), ("high_1.3x", 1.3, -1)):
            mod_case = deepcopy(case)
            mod_fleet = []
            for a in mod_case.fleet:
                s = a.spec
                if s.action == LINE:
                    ns = replace(s, work=max(1, s.work + line_work_delta))
                elif s.action == WATER:
                    ns = replace(s, strength=s.strength * mult)
                else:
                    ns = replace(s, strength=min(0.95, s.strength * mult))
                mod_fleet.append(Agent(a.id, a.kind, a.base, ns))
            mod_case.fleet = mod_fleet
            for pol in ("rolling", "predictive_rollout_v1"):
                sim = _make_legacy_sim(mod_case, pol)
                m, _, _ = _run_sim(sim, wx_fn, mod_case.settings.horizon, name)
                avoided = float(base_burned - m["burned_km2"])
                red_pct = (100.0 * avoided / base_burned) if base_burned > 0 else 0.0
                rows.append(
                    {
                        "track": "D_sensitivity",
                        "cohort": cohort,
                        "scenario": name,
                        "policy": pol,
                        "fleet_config": label,
                        "avoided_km2": avoided,
                        "reduction_pct": red_pct,
                        **m,
                    }
                )
    return rows, trajs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-mcts", action="store_true")
    parser.add_argument("--hist-limit", type=int, default=24)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    synth_names = list(manifest["synthetic_panel"])
    hist_ids = list(manifest["historical_panel_2019_2023"][: args.hist_limit])

    track_a_policies = [
        "none",
        "physics_only",
        "rolling",
        "scheduler_v1",
        "predictive_rollout_no_react",
        "predictive_rollout_v1",
        "predictive_robust_v1",
    ]
    track_b_hist = set(hist_ids[:4] + hist_ids[14:18])
    stress_synth = {"wind", "veer", "clusters", "breach", "boundary", "assets"}
    sens_synth = {"wind", "veer", "clusters"}
    sens_hist = set(hist_ids[:3])
    stress_hist = set(hist_ids[:4])
    mcts_hist = set(hist_ids[:4])

    jobs: list[dict[str, Any]] = []
    for name in synth_names:
        jobs.append(
            {
                "name": name,
                "cohort": "synthetic",
                "track_a_policies": track_a_policies,
                "run_mcts": not args.skip_mcts,
                "run_track_b": True,
                "run_track_c": name in stress_synth,
                "run_track_d": name in sens_synth,
            }
        )
    for eid in hist_ids:
        jobs.append(
            {
                "name": eid,
                "cohort": "historical_2019_2023",
                "track_a_policies": track_a_policies,
                "run_mcts": (not args.skip_mcts) and (eid in mcts_hist),
                "run_track_b": eid in track_b_hist,
                "run_track_c": eid in stress_hist,
                "run_track_d": eid in sens_hist,
            }
        )

    rows: list[dict[str, Any]] = []
    trajectories: list[dict[str, Any]] = []
    t_start = perf_counter()
    print(f"=== Running {len(jobs)} independent case bundles across {args.workers} worker(s) ===", flush=True)

    if args.workers <= 1:
        _init_worker()
        for idx, job in enumerate(jobs, 1):
            r, tr = _run_case_bundle(job)
            rows.extend(r)
            trajectories.extend(tr)
            if idx % 4 == 0 or idx == len(jobs):
                print(f"  Completed {idx}/{len(jobs)} cases ({perf_counter()-t_start:.1f}s)", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker) as pool:
            for idx, (r, tr) in enumerate(pool.map(_run_case_bundle, jobs, chunksize=1), 1):
                rows.extend(r)
                trajectories.extend(tr)
                if idx % 4 == 0 or idx == len(jobs):
                    print(f"  Completed {idx}/{len(jobs)} cases ({perf_counter()-t_start:.1f}s)", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "BENCHMARK_RESULTS.csv", index=False)
    (OUT_DIR / "trajectories.json").write_text(json.dumps(trajectories), encoding="utf-8")
    total_wall = perf_counter() - t_start
    print(f"\nDONE! Saved {len(df)} episodes to {OUT_DIR / 'BENCHMARK_RESULTS.csv'} in {total_wall:.1f}s")

    ta = df[df["track"] == "A_matched_legacy"]
    for cohort in ("synthetic", "historical_2019_2023"):
        sub = ta[ta["cohort"] == cohort]
        print(f"\n--- Track A summary ({cohort}, n={sub['scenario'].nunique()}) ---")
        grp = sub.groupby("policy")[["burned_km2", "avoided_km2", "reduction_pct", "contained", "violations", "escape", "wall_s", "mean_replan_ms"]].mean()
        print(grp.round(4).to_string())


if __name__ == "__main__":
    main()
