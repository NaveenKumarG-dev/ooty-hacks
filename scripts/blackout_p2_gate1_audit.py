"""Gate 1: Exact baseline reproduction, per-unit/per-checkpoint audit, and Gate 5.3 anomaly forensics."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from math import ceil
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ARTIFACTS_DIR,
    CAL_SCENARIO,
    CHECKPOINTS,
    GRID_H,
    GRID_W,
    HORIZON_2,
    OUTPUTS_DIR,
    RAW_DIR,
    REPORTS_DIR,
    SEED,
    cell_id_to_rc,
    rc_to_cell_id,
)
from fireline.blackout.containment_adapter import (
    _sample_states_from_posterior,
    _simulate_plan_rollout,
    _travel_ticks,
    evaluate_containment_sequence,
    load_official_resources,
)
from fireline.blackout.forecasting import _step_ensemble_noisy_or, generate_paired_forecast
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


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _trace_unintervened_arrivals(
    init_ages: np.ndarray,
    edge_probs: np.ndarray,
    burn_duration: int,
    burnable: np.ndarray,
    rng: np.random.Generator,
    horizon_ticks: int = HORIZON_2,
) -> np.ndarray:
    """Return arrival step tensor `(K, 64, 64)` (0 = already affected at t=0, 1..H = ignited at step, 999 = unburned)."""
    K = init_ages.shape[0]
    ages = init_ages.copy()
    arr = np.where(ages >= 1, 0, 999).astype(np.int16)
    for step in range(1, horizon_ticks + 1):
        next_ages = np.empty_like(ages)
        for m in range(K):
            next_ages[m] = _step_ensemble_noisy_or(ages[m : m + 1], edge_probs, burn_duration, burnable, rng)[0]
        newly = (ages == 0) & (next_ages >= 1)
        arr[newly] = step
        ages = next_ages
    return arr


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = perf_counter()

    # 1. Environment, git, and artifact hashes.
    git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    git_branch = subprocess.check_output(["git", "branch", "--show-current"], text=True).strip()
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))

    hashes = {}
    for p_str in (
        "releases/phase52_v4.zip",
        "releases/fireline_phase6_integration.zip",
        "releases/phase3_v1.zip",
        "artifacts/blackout/transition_model.pkl",
        "artifacts/blackout/sensor_model.pkl",
        "artifacts/blackout/frozen_inference_config.json",
        "outputs/blackout/blackout_submission.csv",
        "outputs/blackout/BLIND01_predictions.csv",
        "outputs/blackout/BLIND02_predictions.csv",
        "outputs/blackout/inference_config.json",
        "outputs/blackout/submission_validation.json",
    ):
        p = Path(p_str)
        hashes[p_str] = {"exists": p.is_file(), "bytes": p.stat().st_size if p.is_file() else 0, "sha256": _sha256(p) if p.is_file() else None}

    # 2. Load data & reproduce exact Phase 1 containment benchmark.
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    assims = []
    forecasts = []
    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        assim = assimilate_state(
            pkts, terrain, tmodel, smodel,
            burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            use_observations=cfg["use_observations"], use_reliability=cfg["use_reliability"],
            use_delayed=cfg["use_delayed"], use_robust_weather=cfg["use_robust_weather"],
            use_trend_forecast=cfg["use_trend_forecast"],
        )
        fc = generate_paired_forecast(
            assim, terrain, tmodel,
            n_ensemble=cfg["n_ensemble"], use_uncertainty=cfg["use_uncertainty"],
            rate_scale=cfg["rate_scale"], seed=cfg["seed"],
        )
        assims.append(assim)
        forecasts.append(fc)

    policies = ("none", "rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware")
    repro = evaluate_containment_sequence(
        forecasts, assims, terrain, tmodel, res_df,
        policies=policies, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
        n_eval_worlds=24, seed=SEED,
    )
    prev_p1 = json.loads((REPORTS_DIR / "containment_results.json").read_text(encoding="utf-8"))["policies"]
    exact_match = {}
    for pol in policies:
        diff = abs(repro[pol]["sum_eval_mean_new_burned_cells"] - prev_p1[pol]["sum_eval_mean_new_burned_cells"])
        exact_match[pol] = {
            "reproduced_new_cells": repro[pol]["sum_eval_mean_new_burned_cells"],
            "phase1_new_cells": prev_p1[pol]["sum_eval_mean_new_burned_cells"],
            "abs_diff": diff,
            "exact_match": diff < 1e-12,
            "avoided_cells": repro[pol]["simulated_cells_avoided"],
            "treated_cells": repro[pol]["total_treated_cells"],
            "travel_km": repro[pol]["total_travel_km"],
            "violations": repro[pol]["total_constraint_violations"],
        }

    # 3. Deep per-checkpoint & per-unit failure audit on rolling_milp_fixed6 and predictive_uncertainty_aware.
    unit_audits: dict[str, list[dict[str, Any]]] = {}
    for pol in ("rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware"):
        rows: list[dict[str, Any]] = []
        prev_units = {u.unit_id: u for u in load_official_resources(res_df)}
        for ci, (ck, assim, fc) in enumerate(zip(CHECKPOINTS, assims, forecasts)):
            c_log = repro[pol]["checkpoints"][ci]
            w = assim.weather.history[ck]
            edge_probs = np.clip(tmodel.predict_edge_matrix(terrain, w.u_grid, w.v_grid) * cfg["rate_scale"], 0.0, 0.999999)
            eval_ages = _sample_states_from_posterior(assim.state_probs, terrain.burnable, 24, SEED + 500 + ck)
            arr_t = _trace_unintervened_arrivals(eval_ages, edge_probs, cfg["burn_duration"], terrain.burnable, np.random.default_rng(SEED + 900 + ck))
            no_int_nb, _, _ = _simulate_plan_rollout({}, list(prev_units.values()), eval_ages, edge_probs, cfg["burn_duration"], terrain.burnable, np.random.default_rng(SEED + 900 + ck))

            # Also check actual post-checkpoint CAL01 burned status (retrospective diagnosis ONLY!).
            for u_after in c_log["units_after"]:
                uid = u_after["unit_id"]
                u_before = prev_units[uid]
                tgt_id = c_log["assignments"].get(uid)
                entry: dict[str, Any] = {
                    "cutoff_step": ck,
                    "unit_id": uid,
                    "start_cell_before": rc_to_cell_id(*u_before.pos),
                    "cooldown_before": u_before.cooldown_remaining_ticks,
                    "rem_cap_before": u_before.remaining_capacity,
                    "assigned_target": tgt_id,
                    "speed_m_min": u_before.speed_m_per_min,
                }
                if tgt_id is not None:
                    tr, tc = cell_id_to_rc(tgt_id)
                    tt, dm = _travel_ticks(u_before.pos, (tr, tc), u_before.speed_m_per_min)
                    arr_tick = u_before.cooldown_remaining_ticks + tt + 1
                    cell_arr = arr_t[:, tr, tc]
                    p_already_at_arr = float((cell_arr <= arr_tick).mean())
                    p_would_burn_60 = float((cell_arr <= HORIZON_2).mean())
                    p_would_never_burn = float((cell_arr > HORIZON_2).mean())
                    # Isolated single-unit marginal counterfactual value!
                    solo_nb, _, _ = _simulate_plan_rollout(
                        {uid: (tr, tc)}, [u_before], eval_ages, edge_probs, cfg["burn_duration"], terrain.burnable, np.random.default_rng(SEED + 900 + ck)
                    )
                    solo_saved = float((no_int_nb - solo_nb).mean())
                    # Check if barrier actually applied on any world vs no-op!
                    p_effective_placement = float((cell_arr > arr_tick).mean())
                    entry.update({
                        "dist_m": dm,
                        "travel_ticks": tt,
                        "completion_tick_in_window": arr_tick,
                        "cooldown_after_p1_bug": u_after["cooldown_remaining_ticks"],
                        "true_cooldown_after_6ticks": max(0, arr_tick + int(ceil(u_before.cooldown_min / 10.0)) - 6),
                        "true_cooldown_after_12ticks": max(0, arr_tick + int(ceil(u_before.cooldown_min / 10.0)) - 12),
                        "p_already_burning_before_completion": p_already_at_arr,
                        "p_would_burn_by_h6": p_would_burn_60,
                        "p_never_burns_in_h6": p_would_never_burn,
                        "p_barrier_placed_unburned": p_effective_placement,
                        "solo_cells_avoided": solo_saved,
                        "fc_new6_at_target": float(fc.new_affected_6[tr, tc]),
                        "fc_aff_at_target": float(fc.affected_now[tr, tc]),
                    })
                else:
                    # Find nearest cell with new_affected_6 >= 0.2 to measure why unit was idle.
                    hot = np.argwhere(fc.new_affected_6 >= 0.2)
                    if len(hot) > 0:
                        dists = np.abs(hot[:, 0] - u_before.pos[0]) + np.abs(hot[:, 1] - u_before.pos[1])
                        min_d = float(dists.min() * 100.0)
                        min_tt = int(ceil(min_d / (u_before.speed_m_per_min * 10.0)))
                    else:
                        min_d, min_tt = 0.0, 0
                    reason = (
                        "capacity_exhausted" if u_before.remaining_capacity <= 0
                        else "cooldown_blocked" if u_before.cooldown_remaining_ticks >= HORIZON_2
                        else "unreachable_within_60min" if u_before.cooldown_remaining_ticks + min_tt + 1 > HORIZON_2
                        else "not_selected_from_top36_or_cooldown_delay"
                    )
                    entry.update({"nearest_hot_dist_m": min_d, "nearest_hot_tt": min_tt, "idle_reason": reason})
                rows.append(entry)
            # Advance persistent units using Phase 1's own units_after.
            from fireline.blackout.containment_adapter import BlackoutUnit
            prev_units = {
                d["unit_id"]: BlackoutUnit(
                    unit_id=d["unit_id"], start_cell=d["start_cell"], pos=(d["row"], d["col"]),
                    speed_m_per_min=d["speed_m_per_min"], capacity_cells=d["capacity_cells"],
                    remaining_capacity=d["remaining_capacity"], cooldown_min=d["cooldown_min"],
                    cooldown_remaining_ticks=d["cooldown_remaining_ticks"], treated_cells=d["treated_cells"],
                    travel_m=d["travel_m"], tasks_completed=d["tasks_completed"],
                )
                for d in c_log["units_after"]
            }
        unit_audits[pol] = rows

    # 4. Gate 5.3 Anomaly Forensics (direct inspection from saved JSONs + live recompute of C_physics_only!).
    eval_raw = json.loads((REPORTS_DIR / "cal01_evaluation_raw.json").read_text(encoding="utf-8"))
    stress_raw = json.loads((REPORTS_DIR / "stress_test_results.json").read_text(encoding="utf-8"))

    phys_summary = eval_raw["experiments"]["C_physics_only"]["aggregate"]
    full_summary = eval_raw["experiments"]["F_full_uncertainty"]["aggregate"]
    blackout_stress = stress_raw["total_thermal_blackout"]

    # Re-run C_physics_only at ck=42 to inspect exact predicted cell counts & distribution!
    c_stats = {}
    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        a_phys = assimilate_state(pkts, terrain, tmodel, smodel, burn_duration=5, mode="physics_only")
        gt = cal_truth[cal_truth["cutoff_step"] == ck].copy()
        gt["_idx"] = gt["cell_id"].str[1:].astype(int)
        gt = gt.sort_values("_idx")
        bm = gt["burnable"].values == 1
        c_stats[str(ck)] = {
            "phys_burning_cells": int(a_phys.p_burning.sum()),
            "phys_affected_cells": int(a_phys.p_affected.sum()),
            "true_burning_cells": int(gt.loc[bm, "burning_now"].sum()),
            "true_affected_cells": int(gt.loc[bm, "affected_now"].sum()),
            "overlap_affected_cells": int(((a_phys.p_affected.ravel() > 0.5) & (gt["affected_now"].values == 1)).sum()),
        }

    # Check Phase 1 evaluation aggregation: sum of 5 overlapping/non-overlapping 60-min windows!
    # ck 18->24, 30->36, 42->48, 54->60, 66->72: disjoint 60-min windows separated by 60-min gaps!
    ckpt_windows = [{"ck": c, "window_steps": [c, c + 6], "gap_to_next_ck": (CHECKPOINTS[i + 1] - (c + 6)) if i < 4 else None} for i, c in enumerate(CHECKPOINTS)]

    anomalies = {
        "physics_only_auc_0_5007": {
            "reported_mean_roc_auc": phys_summary["mean_roc_auc"],
            "per_target_roc_auc": {t: phys_summary[t]["roc_auc"] for t in ("burning_now", "affected_now", "new_affected_3", "new_affected_6")},
            "per_target_pred_vs_obs_area": {t: [phys_summary[t]["pred_area_cells"], phys_summary[t]["obs_area_cells"]] for t in ("burning_now", "affected_now", "new_affected_3", "new_affected_6")},
            "per_checkpoint_counts": c_stats,
            "root_cause": (
                "AnisotropicCAModel(base_ros_ms=0.025) produces deterministic binary 0/1 masks with severe under-spread "
                "(only 479 predicted affected-cell-steps vs 6,930 observed — 6.9% coverage — and 104 burning vs 1,443 observed), "
                "causing degenerate binary scores where ~93% of true positives tie at probability 0.0."
            ),
        },
        "stress_blackout_0_9733_vs_main_0_9199": {
            "main_F_full_mean_4target_roc_auc": full_summary["mean_roc_auc"],
            "main_F_full_affected_now_roc_auc": full_summary["affected_now"]["roc_auc"],
            "main_D_transition_only_mean_4target_roc_auc": eval_raw["experiments"]["D_transition_only"]["aggregate"]["mean_roc_auc"],
            "main_D_transition_only_affected_now_roc_auc": eval_raw["experiments"]["D_transition_only"]["aggregate"]["affected_now"]["roc_auc"],
            "stress_total_thermal_blackout_affected_now_auc": blackout_stress["affected_now_auc"],
            "stress_total_thermal_blackout_mean_4target_auc": float(np.mean([
                blackout_stress["burning_now_auc"],
                blackout_stress["affected_now_auc"],
                blackout_stress["new_affected_3_auc"],
                blackout_stress["new_affected_6_auc"],
            ])),
            "root_cause": (
                "Apples-to-oranges comparison in prose: 0.9733 is specifically `affected_now_auc` (one target) under "
                "`total_thermal_blackout` (M=64, full sensor model skipped), whereas 0.9199 is the 4-target MEAN ROC-AUC "
                "of `F_full_uncertainty` (M=128, LOCO sensor model). Comparing like-for-like: `affected_now` AUC dropped "
                "from 0.9804 (full) to 0.9733 (blackout), and 4-target mean AUC dropped from 0.9199 (full) to "
                f"{np.mean([blackout_stress['burning_now_auc'], blackout_stress['affected_now_auc'], blackout_stress['new_affected_3_auc'], blackout_stress['new_affected_6_auc']]):.4f} (blackout)."
            ),
        },
        "containment_window_aggregation": {
            "windows": ckpt_windows,
            "sum_disjoint": True,
            "gap_between_windows_steps": 6,
            "note": (
                "The 5 checkpoint evaluation windows ([18,24], [30,36], [42,48], [54,60], [66,72]) are disjoint (no overlap/duplication), "
                "HOWEVER Phase 1 decremented unit cooldowns by only 6 ticks instead of 12 ticks between checkpoints AND reset cooldown "
                "to full ceil(cooldown_min/10) regardless of arrival tick! Moreover, each checkpoint only allows 1 cell treated per unit "
                "(ignoring multi-cell sequential work within the 60-min window and the 60-min gap)."
            ),
        },
    }

    payload = {
        "git_head": git_head,
        "git_branch": git_branch,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "sklearn": sklearn.__version__,
        },
        "seed": SEED,
        "frozen_config": cfg,
        "artifact_hashes": hashes,
        "phase1_reproduction_check": exact_match,
        "unit_audits": unit_audits,
        "gate5_3_anomalies": anomalies,
        "runtime_s": perf_counter() - t0,
    }
    (OUT_DIR / "BASELINE_REPRODUCTION.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=== PHASE 1 REPRODUCTION CHECK ===")
    for pol, d in exact_match.items():
        print(f"  {pol:30s}: repro={d['reproduced_new_cells']:.4f} p1={d['phase1_new_cells']:.4f} diff={d['abs_diff']:.2e} match={d['exact_match']} avoided={d['avoided_cells']:+.4f} treated={d['treated_cells']}")

    print("\n=== ROLLING MILP FIXED-6 UNIT AUDIT SUMMARY ===")
    rm_rows = [r for r in unit_audits["rolling_milp_fixed6"] if r["assigned_target"] is not None]
    print(f"  Total assigned tasks: {len(rm_rows)}")
    for r in rm_rows:
        print(
            f"  ck={r['cutoff_step']} {r['unit_id']} {r['start_cell_before']}->{r['assigned_target']} "
            f"d={r['dist_m']:.0f}m tt={r['travel_ticks']} arr={r['completion_tick_in_window']} "
            f"cd_p1={r['cooldown_after_p1_bug']}/cd6={r['true_cooldown_after_6ticks']}/cd12={r['true_cooldown_after_12ticks']} "
            f"p_burn_before={r['p_already_burning_before_completion']:.2f} "
            f"p_placed={r['p_barrier_placed_unburned']:.2f} p_never={r['p_never_burns_in_h6']:.2f} "
            f"solo_saved={r['solo_cells_avoided']:+.3f}"
        )
    print("\n=== ANOMALIES ===")
    print("  C_physics_only ck counts:", json.dumps(c_stats))
    print("  Stress blackout 4-target mean AUC:", f"{anomalies['stress_blackout_0_9733_vs_main_0_9199']['stress_total_thermal_blackout_mean_4target_auc']:.4f}")
    print(f"Saved {OUT_DIR / 'BASELINE_REPRODUCTION.json'} ({payload['runtime_s']:.2f}s)")


if __name__ == "__main__":
    main()
