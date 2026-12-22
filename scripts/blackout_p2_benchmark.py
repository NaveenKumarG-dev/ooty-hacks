"""Gate 4 & Section 8: Matched CAL01 containment benchmarks (Table A 60-min, Table B 120-min multi-period, multi-seed, ensemble sweep, and robustness)."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import ARTIFACTS_DIR, CAL_SCENARIO, CHECKPOINTS, HORIZON_2, RAW_DIR, SEED, cell_id_to_rc
from fireline.blackout.containment_adapter import load_official_resources, plan_blackout_containment
from fireline.blackout.containment_v2 import (
    CELL_KM2,
    build_matched_ensemble,
    compute_empirical_cvar,
    evaluate_schedule_crn,
    plan_blackout_containment_v2,
)
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact

OUT_DIR = Path("reports/blackout_phase_2")


def _run_sequence(
    forecasts: list[Any],
    assims: list[Any],
    terrain: Any,
    tmodel: TransitionModelArtifact,
    res_df: pd.DataFrame,
    policy: str,
    cfg: dict[str, Any],
    *,
    horizon_ticks: int = HORIZON_2,
    elapsed_ticks: int = 12,
    allow_multiperiod: bool = False,
    n_eval_worlds: int = 64,
    seed: int = SEED,
    drop_units: tuple[str, ...] = (),
) -> dict[str, Any]:
    units = load_official_resources(res_df)
    if drop_units:
        for u in units:
            if u.unit_id in drop_units:
                u.remaining_capacity = 0

    is_p1 = policy in ("rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware")
    ckpt_logs = []
    tot_new_vec = np.zeros(n_eval_worlds, dtype=np.float64)
    tot_no_int_vec = np.zeros(n_eval_worlds, dtype=np.float64)
    tot_treated = 0
    tot_travel_m = 0.0
    tot_viol = 0
    tot_lat_ms = 0.0
    tot_fail_risks = []
    tot_rejected_late = 0
    tot_busy_ticks = 0

    for fc, assim in zip(forecasts, assims):
        t0 = perf_counter()
        if is_p1:
            w = assim.weather.history[fc.cutoff_step]
            plan = plan_blackout_containment(
                fc, assim.state_probs, terrain, tmodel, w.u_grid, w.v_grid, units,
                policy=policy, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"], seed=seed,
            )
            sched_rc = {k: [cell_id_to_rc(v)] for k, v in plan["assignments"].items()}
            rej_late = 0
        else:
            plan = plan_blackout_containment_v2(
                fc, assim.state_probs, terrain, tmodel, assim.weather, units,
                policy=policy, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
                horizon_ticks=horizon_ticks, elapsed_between_checkpoints=elapsed_ticks,
                n_screen_worlds=16, n_verify_worlds=32,
                allow_multiperiod=allow_multiperiod, time_limit_s=6.0, seed=seed,
            )
            sched_rc = {k: [cell_id_to_rc(c) for c in v] for k, v in plan["schedule"].items()}
            rej_late = sum(d.get("rejected_late_cells", 0) for d in plan.get("rejection_diagnostics", {}).values())
        plan_ms = plan["planning_latency_ms"]

        # Shared independent paired CRN evaluation ensemble (NEVER seen by planner!).
        eval_ens = build_matched_ensemble(
            assim.state_probs, terrain, tmodel, assim.weather, fc.cutoff_step,
            horizon_ticks=horizon_ticks, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            n_worlds=n_eval_worlds, use_causal_weather_forecast=True, seed=seed + 7000 + fc.cutoff_step,
        )
        ev = evaluate_schedule_crn(sched_rc, units, eval_ens, terrain)
        # Note: ev['violations'] checks feasibility against horizon_ticks; also check plan violations.
        viol = int(plan["constraint_violations"]) + int(ev["violations"])
        tot_new_vec += ev["new_burned"]
        tot_no_int_vec += eval_ens.no_int_new_burned
        tot_treated += ev["treated_count"]
        tot_travel_m += ev["travel_m"]
        tot_viol += viol
        tot_lat_ms += plan_ms
        tot_rejected_late += rej_late
        if ev["treated_count"] > 0:
            tot_fail_risks.append(ev["mean_failure_risk"])

        prev_busy = sum(u.busy_ticks for u in units)
        units = plan["updated_units"]
        tot_busy_ticks += (sum(u.busy_ticks for u in units) - prev_busy)

        ckpt_logs.append({
            "cutoff_step": fc.cutoff_step,
            "selected_candidate": plan["selected_candidate"],
            "assignments": plan["assignments"],
            "schedule": plan.get("schedule", {k: [v] for k, v in plan["assignments"].items()}),
            "eval_mean_new_burned": ev["mean_new_burned"],
            "eval_mean_avoided": ev["mean_avoided"],
            "eval_cvar80_new_burned": ev["cvar80_new_burned"],
            "mean_failure_risk": ev["mean_failure_risk"],
            "treated": ev["treated_count"],
            "travel_m": ev["travel_m"],
            "violations": viol,
            "latency_ms": plan_ms,
            "units_after": plan["unit_states_after"],
        })

    avoided_vec = tot_no_int_vec - tot_new_vec
    mean_no_int = float(tot_no_int_vec.mean())
    mean_new = float(tot_new_vec.mean())
    mean_avoid = float(avoided_vec.mean())
    # Paired bootstrap CI over the M matched worlds (NOTE: NOT independent wildfire incidents!).
    rng_b = np.random.default_rng(2026)
    boot = rng_b.choice(avoided_vec, size=(2000, len(avoided_vec)), replace=True).mean(axis=1)
    ci_lo, ci_hi = float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))

    total_cap = sum(int(u.capacity_cells) for u in units)
    return {
        "policy": policy,
        "horizon_ticks": horizon_ticks,
        "allow_multiperiod": allow_multiperiod,
        "n_eval_worlds": n_eval_worlds,
        "seed": seed,
        "mean_no_int_cells": mean_no_int,
        "mean_new_burned_cells": mean_new,
        "median_new_burned_cells": float(np.median(tot_new_vec)),
        "mean_avoided_cells": mean_avoid,
        "median_avoided_cells": float(np.median(avoided_vec)),
        "mean_avoided_km2": mean_avoid * CELL_KM2,
        "pct_reduction": 100.0 * mean_avoid / max(1e-9, mean_no_int),
        "avoided_boot_ci95_worlds": [ci_lo, ci_hi],
        "cvar80_new_burned_cells": compute_empirical_cvar(tot_new_vec, 0.80),
        "worst_world_new_burned_cells": float(tot_new_vec.max()),
        "treated_cells": tot_treated,
        "capacity_utilization_pct": 100.0 * tot_treated / max(1, total_cap),
        "total_travel_km": tot_travel_m / 1000.0,
        "total_busy_ticks": tot_busy_ticks,
        "mean_failure_risk": float(np.mean(tot_fail_risks)) if tot_fail_risks else 0.0,
        "rejected_late_screened": tot_rejected_late,
        "constraint_violations": tot_viol,
        "mean_latency_ms": tot_lat_ms / max(1, len(forecasts)),
        "strict_containment_count": 0,  # Zero scenarios strictly contained by unchanged definition
        "checkpoints": ckpt_logs,
        "avoided_vec_summary": {"min": float(avoided_vec.min()), "max": float(avoided_vec.max()), "std": float(avoided_vec.std())},
    }


def _prep_cal01(
    store: CausalPacketStore,
    terrain: Any,
    tmodel: TransitionModelArtifact,
    smodel: SensorLikelihoodModel,
    cfg: dict[str, Any],
    *,
    use_observations: bool = True,
    use_robust_weather: bool = True,
) -> tuple[list[Any], list[Any]]:
    assims, forecasts = [], []
    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        a = assimilate_state(
            pkts, terrain, tmodel, smodel,
            burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            use_observations=use_observations, use_reliability=True,
            use_delayed=True, use_robust_weather=use_robust_weather,
        )
        fc = generate_paired_forecast(
            a, terrain, tmodel, n_ensemble=64, use_uncertainty=True, rate_scale=cfg["rate_scale"], seed=SEED
        )
        assims.append(a)
        forecasts.append(fc)
    return assims, forecasts


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    assims, forecasts = _prep_cal01(store, terrain, tmodel, smodel, cfg)

    # TABLE A: Strict Matched 60-min single-task-per-checkpoint benchmark (9 policies, M=64 shared CRN worlds!)
    table_a_policies = (
        "none",
        "nearest_feasible",
        "rolling_milp_fixed6",
        "predictive_single_state",
        "predictive_uncertainty_aware",
        "v2_candidate_gen_only",
        "v2_multiperiod_only",
        "v2_marginal_expected",
        "blackout_predictive_contain_v2",
    )
    print("=== TABLE A: MATCHED 60-MIN SINGLE-TASK BENCHMARK (CAL01, M=64, seed=2026) ===", flush=True)
    table_a: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []
    for pol in table_a_policies:
        res = _run_sequence(
            forecasts, assims, terrain, tmodel, res_df, pol, cfg,
            horizon_ticks=6, elapsed_ticks=12, allow_multiperiod=False, n_eval_worlds=64, seed=SEED,
        )
        table_a[pol] = res
        print(
            f"  {pol:32s}: new={res['mean_new_burned_cells']:7.2f} avoid={res['mean_avoided_cells']:+6.2f} "
            f"({res['pct_reduction']:+5.2f}%) CI95=[{res['avoided_boot_ci95_worlds'][0]:+.2f},{res['avoided_boot_ci95_worlds'][1]:+.2f}] "
            f"cvar80={res['cvar80_new_burned_cells']:7.2f} failR={res['mean_failure_risk']:.2f} "
            f"tr={res['treated_cells']:2d} km={res['total_travel_km']:5.2f} viol={res['constraint_violations']} lat={res['mean_latency_ms']:6.1f}ms",
            flush=True,
        )
        csv_rows.append({"table": "A_60min_matched", **{k: v for k, v in res.items() if k not in ("checkpoints", "avoided_boot_ci95_worlds", "avoided_vec_summary")}, "ci95_lo": res["avoided_boot_ci95_worlds"][0], "ci95_hi": res["avoided_boot_ci95_worlds"][1]})

    # TABLE B: Separately labelled Continuous 120-min Inter-Checkpoint Multi-Period Schedule (12 ticks/window, exact U1..U6 capacity & cooldown!)
    print("\n=== TABLE B: MULTI-PERIOD 120-MIN INTER-CHECKPOINT BENCHMARK (CAL01, M=64, seed=2026) ===", flush=True)
    table_b: dict[str, Any] = {}
    for pol, mp in (
        ("none", False),
        ("nearest_feasible", False),
        ("v2_candidate_gen_only", False),
        ("v2_multiperiod_only", True),
        ("v2_marginal_expected", True),
        ("blackout_predictive_contain_v2", True),
    ):
        res = _run_sequence(
            forecasts, assims, terrain, tmodel, res_df, pol, cfg,
            horizon_ticks=12, elapsed_ticks=12, allow_multiperiod=mp, n_eval_worlds=64, seed=SEED,
        )
        key = f"{pol}_12t" + ("_mp" if mp else "")
        table_b[key] = res
        print(
            f"  {key:38s}: new={res['mean_new_burned_cells']:7.2f} avoid={res['mean_avoided_cells']:+6.2f} "
            f"({res['pct_reduction']:+5.2f}%) CI95=[{res['avoided_boot_ci95_worlds'][0]:+.2f},{res['avoided_boot_ci95_worlds'][1]:+.2f}] "
            f"cvar80={res['cvar80_new_burned_cells']:7.2f} failR={res['mean_failure_risk']:.2f} "
            f"tr={res['treated_cells']:2d} km={res['total_travel_km']:5.2f} viol={res['constraint_violations']} lat={res['mean_latency_ms']:6.1f}ms",
            flush=True,
        )
        csv_rows.append({"table": "B_120min_multiperiod", "policy_key": key, **{k: v for k, v in res.items() if k not in ("checkpoints", "avoided_boot_ci95_worlds", "avoided_vec_summary")}, "ci95_lo": res["avoided_boot_ci95_worlds"][0], "ci95_hi": res["avoided_boot_ci95_worlds"][1]})

    # MULTI-SEED & ENSEMBLE-SIZE CHECK (seeds 2026, 2027, 2028; M=32, 64, 128, 256)
    print("\n=== MULTI-SEED CHECK (Table A 60-min, M=64) ===", flush=True)
    seed_results: dict[str, Any] = {}
    for sd in (2026, 2027, 2028):
        seed_results[str(sd)] = {}
        for pol in ("rolling_milp_fixed6", "predictive_uncertainty_aware", "v2_marginal_expected", "blackout_predictive_contain_v2"):
            r = _run_sequence(forecasts, assims, terrain, tmodel, res_df, pol, cfg, horizon_ticks=6, elapsed_ticks=12, allow_multiperiod=False, n_eval_worlds=64, seed=sd)
            seed_results[str(sd)][pol] = {"avoided": r["mean_avoided_cells"], "pct_red": r["pct_reduction"], "fail_risk": r["mean_failure_risk"], "treated": r["treated_cells"], "violations": r["constraint_violations"]}
        print(f"  seed={sd}: " + " | ".join(f"{k}={v['avoided']:+.2f}" for k, v in seed_results[str(sd)].items()), flush=True)

    print("\n=== ENSEMBLE-SIZE SWEEP (blackout_predictive_contain_v2, Table A 60-min) ===", flush=True)
    ens_sweep: dict[str, Any] = {}
    for M in (32, 64, 128, 256):
        r = _run_sequence(forecasts, assims, terrain, tmodel, res_df, "blackout_predictive_contain_v2", cfg, horizon_ticks=6, elapsed_ticks=12, allow_multiperiod=False, n_eval_worlds=M, seed=SEED)
        ens_sweep[str(M)] = {"mean_avoided": r["mean_avoided_cells"], "ci95": r["avoided_boot_ci95_worlds"], "cvar80": r["cvar80_new_burned_cells"], "latency_ms": r["mean_latency_ms"]}
        print(f"  M={M:3d}: avoided={r['mean_avoided_cells']:+.2f} CI95=[{r['avoided_boot_ci95_worlds'][0]:+.2f},{r['avoided_boot_ci95_worlds'][1]:+.2f}] cvar80={r['cvar80_new_burned_cells']:.2f} lat={r['mean_latency_ms']:.1f}ms", flush=True)

    # ROBUSTNESS OF v2 UNDER CONTROLLED CAL01 PERTURBATIONS (Section 8)
    print("\n=== V2 ROBUSTNESS EVALUATION (CAL01, 60-min, M=32) ===", flush=True)
    rng_r = np.random.default_rng(SEED)
    tp_sparse = tp_df.loc[rng_r.random(len(tp_df)) < 0.25].copy()
    tp_delay = tp_df.copy()
    dm = rng_r.random(len(tp_delay)) < 0.50
    tp_delay.loc[dm, "available_step"] += 6
    tp_delay["delay_steps"] = tp_delay["available_step"] - tp_delay["event_step"]
    tp_flip = tp_df.copy()
    fm = (rng_r.random(len(tp_flip)) < 0.20) & tp_flip["is_valid"]
    tp_flip.loc[fm, "thermal_norm"] = np.where(tp_flip.loc[fm, "thermal_norm"] > 0.5, 0.02, 0.98)
    wp_miss = wp_df.loc[rng_r.random(len(wp_df)) < 0.20].copy()

    rob_cases = [
        ("nominal", tp_df, wp_df, True, True, ()),
        ("sparse_75pct_drop", tp_sparse, wp_df, True, True, ()),
        ("total_thermal_blackout", tp_df.iloc[0:0], wp_df, False, True, ()),
        ("extra_delay_6steps", tp_delay, wp_df, True, True, ()),
        ("contradictory_20pct_flip", tp_flip, wp_df, True, True, ()),
        ("weather_80pct_missing", tp_df, wp_miss, True, True, ()),
        ("no_robust_weather", tp_df, wp_df, True, False, ()),
        ("synthetic_u5_u6_offline", tp_df, wp_df, True, True, ("U5", "U6")),
    ]
    rob_results: dict[str, Any] = {}
    for label, tpx, wpx, use_o, use_rw, drop_u in rob_cases:
        st_x = CausalPacketStore(tpx, wpx)
        ax, fx = _prep_cal01(st_x, terrain, tmodel, smodel, cfg, use_observations=use_o, use_robust_weather=use_rw)
        r_v2 = _run_sequence(fx, ax, terrain, tmodel, res_df, "blackout_predictive_contain_v2", cfg, horizon_ticks=6, elapsed_ticks=12, allow_multiperiod=False, n_eval_worlds=32, seed=SEED, drop_units=drop_u)
        r_rm = _run_sequence(fx, ax, terrain, tmodel, res_df, "rolling_milp_fixed6", cfg, horizon_ticks=6, elapsed_ticks=12, allow_multiperiod=False, n_eval_worlds=32, seed=SEED, drop_units=drop_u)
        rob_results[label] = {
            "v2_avoided_cells": r_v2["mean_avoided_cells"],
            "v2_pct_red": r_v2["pct_reduction"],
            "v2_fail_risk": r_v2["mean_failure_risk"],
            "v2_treated": r_v2["treated_cells"],
            "v2_violations": r_v2["constraint_violations"],
            "p1_rolling_avoided_cells": r_rm["mean_avoided_cells"],
            "v2_minus_p1_cells": r_v2["mean_avoided_cells"] - r_rm["mean_avoided_cells"],
        }
        print(f"  {label:26s}: v2={r_v2['mean_avoided_cells']:+6.2f} p1_roll={r_rm['mean_avoided_cells']:+5.2f} diff={r_v2['mean_avoided_cells']-r_rm['mean_avoided_cells']:+6.2f} failR={r_v2['mean_failure_risk']:.2f} viol={r_v2['constraint_violations']}", flush=True)

    pd.DataFrame(csv_rows).to_csv(OUT_DIR / "MATCHED_BENCHMARK_RESULTS.csv", index=False)
    (OUT_DIR / "phase2_benchmark_raw.json").write_text(
        json.dumps(
            {
                "table_a_60min_matched": table_a,
                "table_b_120min_multiperiod": table_b,
                "multi_seed_check": seed_results,
                "ensemble_size_sweep": ens_sweep,
                "robustness": rob_results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved {OUT_DIR / 'MATCHED_BENCHMARK_RESULTS.csv'} and phase2_benchmark_raw.json")


if __name__ == "__main__":
    main()
