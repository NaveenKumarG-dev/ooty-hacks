"""Phase 8.1: Matched counterfactual CONTAIN evaluation on 24 strict independent 2014 wildfires.

Zero outcome peeking:
- Selects 24 D20 dynamic Wildfire tile-0 starts deterministically using
  sort_values(["macro_region", "initial100", "event_id"]) and np.linspace.
- Holds initial fire state, terrain, weather (issue persistence), fleet, depot, and planner
  settings constant across all 8 policies:
    none, static, greedy, hungarian, milp, rolling_no_ai, physics_only, both (app default).
- Also runs sensitivity checks on 6 evenly spaced incidents (depot_half, depot_double,
  wind_plus_50pct, engine_grouped).
- Explicitly counterfactual under synthetic resource/staging assumptions — NOT historical
  firefighting ground truth.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import fireline.data  # noqa: F401
import numpy as np
import pandas as pd
import torch

from fireline.contain.navigation import Terrain
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import LINE, RET, SPECS, Agent, WATER
from fireline.predictive import Predictor, environmental_vulnerability
from fireline.predictive.inputs import WX_KEYS, engines
from fireline.react.benchmark import weather_index
from fireline.react.environment import WeatherState, WildfireSimEnv
from scripts.p81_build_2014_windows import _load_2014_compact_for_sim

OUT = Path("reports/phase_8_1")
DATA = Path("artifacts/phase81/phase81_v1")
STORE = Path("artifacts/models/phase3_v1")

BASE_DEPOT = {LINE: 12, WATER: 8000, RET: 4000}
POLICIES = [
    ("none", "none", False),
    ("static", "static", True),
    ("greedy", "greedy", True),
    ("hungarian", "hungarian", True),
    ("milp", "milp", True),
    ("rolling_no_ai", "rolling", False),
    ("physics_only", "physics_only", False),
    ("both", "rolling", True),
]


def _stage_fleet_and_assets(sc, roads: np.ndarray):
    r, c = np.indices((64, 64))
    valid = np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    if sc.operational_valid_mask is not None:
        valid &= sc.operational_valid_mask
    water = sc.fuel_code_40 == 98
    blocked = np.zeros_like(valid)

    # Initial fire centroid strictly from t=0 observed fire mask (zero future leakage)
    fr, fc = np.where(sc.initial_fire_mask)
    r0, c0 = int(round(fr.mean())), int(round(fc.mean()))

    # Synthetic 7x7 asset box offset downwind/east of t=0 centroid (matches scenarios.py size)
    assets = np.zeros((64, 64), np.float32)
    r_lo, r_hi = max(0, r0 - 3), min(64, r0 + 4)
    c_lo, c_hi = max(0, c0 + 2), min(64, c0 + 9)
    assets[r_lo:r_hi, c_lo:c_hi] = 1.0

    terrain = Terrain(sc.slope_deg, valid, roads, water, blocked, assets)
    base_r = int(np.clip(r0 + 4, 0, 63))
    base_c = int(np.clip(c0 - 4, 0, 63))
    fleet = []
    for i, kind in enumerate(SPECS):
        ok = np.isfinite(terrain.cost(SPECS[kind], sc.initial_fire_mask)) & (~sc.initial_fire_mask)
        if not ok.any():
            continue
        pos = np.unravel_index(
            np.argmin(np.where(ok, (r - base_r) ** 2 + (c - (base_c - i)) ** 2, np.inf)), r.shape
        )
        fleet.append(Agent(f"{kind}-1", kind, tuple(map(int, pos))))
    return terrain, fleet, (r0, c0)


def _scale_wind(wx: WeatherState, factor: float) -> WeatherState:
    return WeatherState(
        wind_speed_ms=(wx.wind_speed_ms * factor).astype(np.float32),
        wind_dir_from_deg=wx.wind_dir_from_deg,
        dead_fm_1h_pct=wx.dead_fm_1h_pct,
        dead_fm_10h_pct=wx.dead_fm_10h_pct,
        dead_fm_100h_pct=wx.dead_fm_100h_pct,
        live_herb_fm_pct=wx.live_herb_fm_pct,
        live_woody_fm_pct=wx.live_woody_fm_pct,
        temperature_c=wx.temperature_c,
    )


def _run_episode(sc, wx, terrain, fleet, depot, engine_name, policy_lbl, policy_key, pred, prevent, params, cfg):
    eng_idx = {"aniso": 1, "grouped": 2}[engine_name]
    env = WildfireSimEnv(sc, engines(params)[eng_idx], seed=2026)
    sim = Simulation(
        env=env,
        terrain=terrain,
        agents=fleet,
        reserves=depot,
        policy=policy_key,
        cfg=cfg,
        pred=pred,
        prevent=prevent,
        record=False,
    )
    for _ in range(cfg.horizon):
        sim.step(wx)
    m = sim.metrics()
    m["label"] = policy_lbl
    m["engine"] = engine_name
    m["n_units"] = len(fleet)
    return m


def main() -> None:
    t0 = time.perf_counter()
    torch.set_num_threads(2)
    models = Predictor(STORE, all_models=False)
    params = models.config["physics"]
    cfg = Settings()

    samples = pd.read_csv(OUT / "samples_2014.csv")
    d20 = (
        samples[(samples["Incid_Type"] == "Wildfire") & samples["cohort_D20"] & (samples["tile_idx"] == 0)]
        .drop_duplicates("event_id")
        .sort_values(["macro_region", "initial100", "event_id"])
        .reset_index(drop=True)
    )
    if len(d20) < 24:
        raise ValueError(f"Expected >=24 D20 WF incidents, got {len(d20)}")
    sel_idx = np.linspace(0, len(d20) - 1, 24, dtype=int)
    panel = d20.iloc[sel_idx].copy().reset_index(drop=True)
    panel["is_sensitivity_subset"] = False
    sens_idx = np.linspace(0, len(panel) - 1, 6, dtype=int)
    panel.loc[sens_idx, "is_sensitivity_subset"] = True
    panel[
        ["event_id", "macro_region", "initial100", "initial", "wind_speed_ms", "m1_pct", "slope_mean_deg", "gap_box_19_23_all_m", "is_sensitivity_subset"]
    ].to_csv(OUT / "contain_panel_2014.csv", index=False)

    print(f"[p81_contain] Running 24 matched D20 WF incidents x 8 policies = 192 episodes...", flush=True)
    runs: list[dict] = []
    sens_runs: list[dict] = []

    for i, row in enumerate(panel.itertuples()):
        pair_npz = Path(row.pair_npz)
        pair_json = pair_npz.with_suffix(".json")
        inc = _load_2014_compact_for_sim(pair_npz, pair_json)
        meta = inc["meta"]
        idx0 = weather_index(inc["wx_ts"], inc["fire_ts"][0])
        wx0 = WeatherState(*(inc["wx_stack"][k][idx0] for k in WX_KEYS), temperature_c=np.nan_to_num(inc["t2m_arr"][idx0], nan=20.0))
        sc = inc["scenario"]

        sc_ch = meta["static_channels"]
        roads = (inc["s_data"][sc_ch.index("roads_mask")] > 0) if "roads_mask" in sc_ch else np.zeros((64, 64), bool)
        terrain, fleet, (r0, c0) = _stage_fleet_and_assets(sc, roads)

        fc_ch = meta["fire_channels"]
        frp = np.nan_to_num(inc["f_data"][0, fc_ch.index("frp_w_m2")]) if "frp_w_m2" in fc_ch else np.zeros((64, 64), np.float32)

        with np.load(DATA / f"{row.tile}.npz") as wd:
            tp24 = wd["tp24_100"]
            t2m = wd["t2m_100"]

        # Only compute PREVENT when real tp24 & t2m are finite (never fabricate 0 rain!)
        prevent = None
        prevent_ok = False
        if np.isfinite(tp24).any() and np.isfinite(t2m).any():
            try:
                v = environmental_vulnerability(
                    fuel_model_40=sc.fuel_code_40,
                    slope_deg=sc.slope_deg,
                    dead_fm_1h_pct=wx0.dead_fm_1h_pct,
                    wind_speed_ms=wx0.wind_speed_ms,
                    temperature_c=t2m,
                    precipitation_24h_mm=tp24,
                    valid_mask=sc.operational_valid_mask,
                )
                prevent = v.relative_percentile
                prevent_ok = True
            except ValueError:
                prevent = None

        pred = models.predict(sc, wx0, frp, hours=12)

        # Matched 8-policy evaluation on default aniso engine
        base_burned = None
        for plbl, pkey, use_ai in POLICIES:
            m = _run_episode(
                sc, wx0, terrain, fleet, BASE_DEPOT, "aniso", plbl, pkey,
                pred if use_ai else None,
                prevent if use_ai else None,
                params, cfg,
            )
            if plbl == "none":
                base_burned = m["burned_km2"]
            avoided = base_burned - m["burned_km2"]
            red_pct = (100.0 * avoided / base_burned) if base_burned > 0 else 0.0
            runs.append(
                dict(
                    event_id=row.event_id,
                    macro_region=row.macro_region,
                    initial_cells=int(sc.initial_fire_mask.sum()),
                    prevent_available=prevent_ok,
                    avoided_km2=avoided,
                    reduction_pct=red_pct,
                    **m,
                )
            )

        # Sensitivity variants on 6 deterministic subset incidents
        if bool(row.is_sensitivity_subset):
            variants = [
                ("baseline", "aniso", wx0, BASE_DEPOT, pred),
                ("depot_half", "aniso", wx0, {LINE: 6, WATER: 4000, RET: 2000}, pred),
                ("depot_double", "aniso", wx0, {LINE: 24, WATER: 16000, RET: 8000}, pred),
                ("wind_plus_50pct", "aniso", _scale_wind(wx0, 1.5), BASE_DEPOT, models.predict(sc, _scale_wind(wx0, 1.5), frp, hours=12)),
                ("engine_grouped", "grouped", wx0, BASE_DEPOT, pred),
            ]
            for vname, eng, wv, dep, prv in variants:
                v_base = None
                for plbl, pkey, use_ai in (("none", "none", False), ("physics_only", "physics_only", False), ("both", "rolling", True)):
                    m = _run_episode(
                        sc, wv, terrain, fleet, dep, eng, plbl, pkey,
                        prv if use_ai else None,
                        prevent if use_ai else None,
                        params, cfg,
                    )
                    if plbl == "none":
                        v_base = m["burned_km2"]
                    sens_runs.append(
                        dict(
                            variant=vname,
                            event_id=row.event_id,
                            macro_region=row.macro_region,
                            avoided_km2=v_base - m["burned_km2"],
                            reduction_pct=(100.0 * (v_base - m["burned_km2"]) / v_base) if v_base > 0 else 0.0,
                            **m,
                        )
                    )
        print(f"[p81_contain] {i+1}/24 {row.event_id} ({row.macro_region}) units={len(fleet)} prev={prevent_ok} | {time.perf_counter()-t0:.1f}s", flush=True)

    rdf = pd.DataFrame(runs)
    sdf = pd.DataFrame(sens_runs)
    rdf.to_csv(OUT / "contain_runs_2014.csv", index=False)
    sdf.to_csv(OUT / "contain_sensitivity_2014.csv", index=False)

    # Summary + paired incident-clustered bootstrap (B=5000, seed=2026)
    num_cols = [
        "burned_km2", "new_km2", "avoided_km2", "reduction_pct", "contained", "escape",
        "asset_km2", "water_l", "retardant_l", "line_m", "travel_km", "utilisation",
        "tasks", "completion", "refills", "aborts", "violations", "unreachable",
        "fallbacks", "reroutes", "withdrawal_used", "budget_used", "planner_s", "total_s",
    ]
    summary = rdf.groupby("label")[num_cols].mean().reset_index()
    summary.to_csv(OUT / "contain_summary_2014.csv", index=False)

    pairs = []
    comparisons = [
        ("both", "none"), ("both", "static"), ("both", "greedy"), ("both", "hungarian"),
        ("both", "milp"), ("both", "rolling_no_ai"), ("both", "physics_only"),
        ("physics_only", "none"), ("rolling_no_ai", "physics_only"), ("milp", "greedy"),
    ]
    for a, b in comparisons:
        for mk in ("burned_km2", "avoided_km2", "reduction_pct", "asset_km2", "travel_km", "planner_s"):
            piv = rdf[rdf["label"].isin([a, b])].pivot(index="event_id", columns="label", values=mk).dropna()
            diff = (piv[a] - piv[b]).to_numpy()
            rng = np.random.default_rng(2026)
            boot = rng.choice(diff, size=(5000, len(diff))).mean(axis=1)
            lo, hi = np.quantile(boot, [0.025, 0.975])
            pairs.append(
                dict(
                    model=a, control=b, metric=mk, n=len(diff),
                    first=float(piv[a].mean()), second=float(piv[b].mean()),
                    delta=float(diff.mean()), lo=float(lo), hi=float(hi),
                )
            )
    pd.DataFrame(pairs).to_csv(OUT / "contain_paired_2014.csv", index=False)
    print(f"[p81_contain] ALL CONTAIN EVALUATIONS COMPLETE in {time.perf_counter()-t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
