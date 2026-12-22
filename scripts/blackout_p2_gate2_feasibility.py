"""Gate 2: Causal resource feasibility analysis, arrival-time distributions, exact small-instance ref, and non-causal CAL01 oracle."""

from __future__ import annotations

import itertools
import json
from math import ceil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ARTIFACTS_DIR,
    CAL_SCENARIO,
    CHECKPOINTS,
    GRID_H,
    GRID_W,
    HORIZON_2,
    RAW_DIR,
    SEED,
    cell_id_to_rc,
    rc_to_cell_id,
)
from fireline.blackout.containment_adapter import (
    _sample_states_from_posterior,
    _simulate_plan_rollout,
    _travel_ticks,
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


def _fire_arrival_ensemble(
    init_ages: np.ndarray,
    edge_probs: np.ndarray,
    burn_duration: int,
    burnable: np.ndarray,
    horizon_ticks: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Return `(arr_steps, baseline_new_burned)` using paired exogenous random draws."""
    K = init_ages.shape[0]
    rng = np.random.default_rng(seed)
    ages = init_ages.copy()
    start_aff = (ages >= 1).sum(axis=(1, 2)).astype(np.float64)
    arr = np.where(ages >= 1, 0, 999).astype(np.int16)
    for step in range(1, horizon_ticks + 1):
        next_ages = np.empty_like(ages)
        for m in range(K):
            next_ages[m] = _step_ensemble_noisy_or(ages[m : m + 1], edge_probs, burn_duration, burnable, rng)[0]
        newly = (ages == 0) & (next_ages >= 1)
        arr[newly] = step
        ages = next_ages
    return arr, (ages >= 1).sum(axis=(1, 2)).astype(np.float64) - start_aff


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    units_init = load_official_resources(res_df)
    rr, cc = np.indices((GRID_H, GRID_W))
    feasibility_by_ck: dict[str, Any] = {}
    maps_out: dict[str, np.ndarray] = {}

    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        assim = assimilate_state(
            pkts, terrain, tmodel, smodel,
            burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            use_observations=True, use_reliability=True, use_delayed=True, use_robust_weather=True,
        )
        fc = generate_paired_forecast(
            assim, terrain, tmodel, n_ensemble=64, use_uncertainty=True, rate_scale=cfg["rate_scale"], seed=SEED
        )
        w = assim.weather.history[ck]
        edge_probs = np.clip(tmodel.predict_edge_matrix(terrain, w.u_grid, w.v_grid) * cfg["rate_scale"], 0.0, 0.999999)
        ages = _sample_states_from_posterior(assim.state_probs, terrain.burnable, 32, SEED + 500 + ck)
        arr_ens, no_int_nb = _fire_arrival_ensemble(ages, edge_probs, cfg["burn_duration"], terrain.burnable, HORIZON_2, SEED + 900 + ck)

        # Compute per-unit causal temporal feasibility & P(fire_arrival > T_completion + 0)
        p_threat = ((arr_ens >= 1) & (arr_ens <= HORIZON_2)).mean(axis=0)  # will burn within 60 min
        any_reachable = np.zeros((GRID_H, GRID_W), dtype=bool)
        any_timely_50 = np.zeros((GRID_H, GRID_W), dtype=bool)
        min_comp_map = np.full((GRID_H, GRID_W), 99, dtype=np.int16)
        per_unit_stats = []
        for u in units_init:
            dist_m = 100.0 * (np.abs(rr - u.pos[0]) + np.abs(cc - u.pos[1]))
            tt = np.ceil(dist_m / (u.speed_m_per_min * 10.0)).astype(np.int16)
            t_comp = tt + 1  # service time = 1 tick (10 min), assuming ready at start
            reach_mask = terrain.burnable & (t_comp <= HORIZON_2)
            # P(T_fire_arrival > T_completion)
            p_timely = (arr_ens > t_comp[None, :, :]).mean(axis=0)
            # Timely threatened cells: P(burn within 60) >= 0.25 AND P(arrive before fire) >= 0.50
            timely_threat = reach_mask & (p_threat >= 0.25) & (p_timely >= 0.50)
            any_reachable |= reach_mask
            any_timely_50 |= timely_threat
            min_comp_map = np.minimum(min_comp_map, np.where(reach_mask, t_comp, 99))
            per_unit_stats.append({
                "unit_id": u.unit_id,
                "start_cell": u.start_cell,
                "reachable_cells_60m": int(reach_mask.sum()),
                "timely_threatened_cells_60m": int(timely_threat.sum()),
                "max_possible_treatments_60m_from_front": int(1 + max(0, (HORIZON_2 - 1) // int(ceil(u.cooldown_min / 10.0) + 1))),
                "capacity_cells": u.capacity_cells,
            })

        # Single-cell marginal counterfactual leverage across top-40 timely threatened cells (from initial corner positions)
        # AND across top-40 threatened cells with ZERO travel delay (perfect-position diagnostic!).
        threat_score = p_threat * (arr_ens > min_comp_map[None, :, :]).mean(axis=0) * terrain.burnable
        cand_idx = np.argsort(-threat_score.ravel(), kind="stable")[:30]
        single_lever_reachable = []
        for idx in cand_idx:
            if threat_score.flat[idx] <= 0.05:
                continue
            r, c = divmod(int(idx), GRID_W)
            # Best unit that can reach (r, c) fastest
            best_u = min(units_init, key=lambda u: _travel_ticks(u.pos, (r, c), u.speed_m_per_min)[0])
            nb, _, tc = _simulate_plan_rollout({best_u.unit_id: (r, c)}, [best_u], ages, edge_probs, cfg["burn_duration"], terrain.burnable, np.random.default_rng(SEED + 900 + ck))
            saved = float((no_int_nb - nb).mean())
            single_lever_reachable.append({"cell_id": rc_to_cell_id(r, c), "unit": best_u.unit_id, "saved_cells": saved, "p_threat": float(p_threat[r, c]), "t_comp": int(min_comp_map[r, c])})
        single_lever_reachable.sort(key=lambda d: -d["saved_cells"])

        # Diagnostic 2: What if a barrier of 6 contiguous cells is placed right at the leading edge at step 1 (ZERO travel, RELAXED bound)?
        mean_threat = p_threat.copy()
        hot6_idx = np.argsort(-mean_threat.ravel(), kind="stable")[:6]
        zero_delay_ages = ages.copy()
        eff_b_relaxed = np.broadcast_to(terrain.burnable, (32, GRID_H, GRID_W)).copy()
        for idx in hot6_idx:
            r, c = divmod(int(idx), GRID_W)
            eff_b_relaxed[:, r, c] = np.where(zero_delay_ages[:, r, c] == 0, False, eff_b_relaxed[:, r, c])
        # Roll forward with relaxed barrier
        rng_r = np.random.default_rng(SEED + 900 + ck)
        start_a = (zero_delay_ages >= 1).sum(axis=(1, 2)).astype(np.float64)
        for _ in range(HORIZON_2):
            nx = np.empty_like(zero_delay_ages)
            for m in range(32):
                nx[m] = _step_ensemble_noisy_or(zero_delay_ages[m : m + 1], edge_probs, cfg["burn_duration"], eff_b_relaxed[m], rng_r)[0]
            zero_delay_ages = nx
        relaxed6_saved = float((no_int_nb - ((zero_delay_ages >= 1).sum(axis=(1, 2)) - start_a)).mean())

        # Save maps for ck=42 & ck=18 visualizations.
        maps_out[f"ck{ck}_p_threat"] = p_threat.astype(np.float32)
        maps_out[f"ck{ck}_min_comp"] = min_comp_map
        maps_out[f"ck{ck}_timely50"] = any_timely_50.astype(np.uint8)
        maps_out[f"ck{ck}_expected_arr"] = np.where(arr_ens < 999, arr_ens, 7).mean(axis=0).astype(np.float32)

        feasibility_by_ck[str(ck)] = {
            "expected_new_burned_60m_cells": float(no_int_nb.mean()),
            "total_threatened_cells_ge_0_25": int((p_threat >= 0.25).sum()),
            "any_unit_reachable_60m_cells": int(any_reachable.sum()),
            "any_unit_timely_threatened_cells": int(any_timely_50.sum()),
            "fleet_total_capacity_remaining": 59,
            "per_unit_from_initial": per_unit_stats,
            "top5_single_cell_marginal_reachable": single_lever_reachable[:5],
            "relaxed_zero_travel_6cell_head_saved_cells": relaxed6_saved,
            "growth_to_6cell_treatment_ratio": float(no_int_nb.mean() / 6.0),
        }
        print(
            f"ck={ck}: E[new60]={no_int_nb.mean():6.1f} thr>=0.25={int((p_threat >= 0.25).sum()):4d} "
            f"timely50={int(any_timely_50.sum()):4d} best_1cell={single_lever_reachable[0]['saved_cells'] if single_lever_reachable else 0.0:+.2f} "
            f"relaxed_6cell_t0={relaxed6_saved:+.2f}"
        )

    # 2. Exact small-instance reference at ck=18 (exhaustive enumeration over top-8 timely cells for 2 units).
    pkts18 = store.get_available_packets(CAL_SCENARIO, 18)
    a18 = assimilate_state(pkts18, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, obs_weight=1.8)
    w18 = a18.weather.history[18]
    ep18 = np.clip(tmodel.predict_edge_matrix(terrain, w18.u_grid, w18.v_grid) * 0.5, 0.0, 0.999999)
    ages18 = _sample_states_from_posterior(a18.state_probs, terrain.burnable, 16, SEED + 518)
    arr18, no18 = _fire_arrival_ensemble(ages18, ep18, 5, terrain.burnable, HORIZON_2, SEED + 918)
    # Two closest units at ck=18: U5 (C0032) and U6 (C2048).
    u_pair = [u for u in units_init if u.unit_id in ("U5", "U6")]
    p_thr18 = ((arr18 >= 1) & (arr18 <= HORIZON_2)).mean(axis=0)
    t_comp_min18 = np.minimum(
        np.ceil(100.0 * (np.abs(rr - u_pair[0].pos[0]) + np.abs(cc - u_pair[0].pos[1])) / (u_pair[0].speed_m_per_min * 10.0)) + 1,
        np.ceil(100.0 * (np.abs(rr - u_pair[1].pos[0]) + np.abs(cc - u_pair[1].pos[1])) / (u_pair[1].speed_m_per_min * 10.0)) + 1,
    )
    sc18 = p_thr18 * (arr18 > t_comp_min18[None, :, :]).mean(axis=0) * terrain.burnable
    top8 = [divmod(int(i), GRID_W) for i in np.argsort(-sc18.ravel(), kind="stable")[:8]]
    best_exact = (-1e9, {})
    n_enum = 0
    for c0, c1 in itertools.permutations(top8, 2):
        n_enum += 1
        nb, _, _ = _simulate_plan_rollout({"U5": c0, "U6": c1}, u_pair, ages18, ep18, 5, terrain.burnable, np.random.default_rng(SEED + 918))
        sv = float((no18 - nb).mean())
        if sv > best_exact[0]:
            best_exact = (sv, {"U5": rc_to_cell_id(*c0), "U6": rc_to_cell_id(*c1)})
    # Compare against sum of individual solo gains (submodularity / synergy check!).
    solo_sum = 0.0
    for uid, cid in best_exact[1].items():
        uu = next(u for u in u_pair if u.unit_id == uid)
        nb, _, _ = _simulate_plan_rollout({uid: cell_id_to_rc(cid)}, [uu], ages18, ep18, 5, terrain.burnable, np.random.default_rng(SEED + 918))
        solo_sum += float((no18 - nb).mean())
    exact_ref = {
        "instance": "CAL01 ck=18, units=[U5, U6], top-8 timely cells (56 pairs enumerated)",
        "n_pairs_evaluated": n_enum,
        "best_pair": best_exact[1],
        "exact_best_saved_cells": best_exact[0],
        "sum_of_solo_saved_cells": solo_sum,
        "synergy_cells": best_exact[0] - solo_sum,
    }
    print(f"EXACT REF (ck=18, U5+U6, 56 pairs): best={best_exact[1]} saved={best_exact[0]:+.3f} (solo_sum={solo_sum:+.3f}, synergy={exact_ref['synergy_cells']:+.3f})")

    # 3. RETROSPECTIVE NON-CAUSAL CAL01-TRUTH ORACLE (DIAGNOSIS ONLY — NEVER DEPLOYABLE!)
    # Uses exact ground-truth CAL01 state at t=18 to test:
    # (a) 1-cell-per-unit-per-checkpoint (5*6=30 max placements) with fixed cooldowns
    # (b) FULL continuous multi-cell line anchored directly at t=18 fire head (59 total capacity, zero travel!)
    gt18 = cal_truth[cal_truth["cutoff_step"] == 18].copy()
    gt18["_idx"] = gt18["cell_id"].str[1:].astype(int)
    gt18 = gt18.sort_values("_idx")
    burn18 = gt18["burning_now"].to_numpy().reshape(GRID_H, GRID_W) == 1
    aff18 = gt18["affected_now"].to_numpy().reshape(GRID_H, GRID_W) == 1
    oracle_ages0 = np.zeros((1, GRID_H, GRID_W), dtype=np.int16)
    oracle_ages0[0, aff18] = 6
    oracle_ages0[0, burn18] = 1
    # Check 6-tick and 48-tick (18 -> 66!) unintervened spread from t=18 truth using CAL01 wind!
    pkts66 = store.get_available_packets(CAL_SCENARIO, 66)
    w_all = assimilate_state(pkts66, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, use_observations=False).weather.history
    # True rollout 18->66 (48 ticks) with no intervention vs 6..59 contiguous head-fire barrier at t=19 (relaxed upper reference!).
    def _run_48(barrier_cells: list[tuple[int, int]], start_tick: int = 1) -> int:
        ag = oracle_ages0.copy()
        eff_b = terrain.burnable.copy()
        rng_o = np.random.default_rng(SEED)
        for h in range(1, 49):
            w = w_all[18 + h]
            ep = np.clip(tmodel.predict_edge_matrix(terrain, w.u_grid, w.v_grid) * 0.5, 0.0, 0.999999)
            ag = _step_ensemble_noisy_or(ag, ep, 5, eff_b, rng_o)
            if h == start_tick:
                for r, c in barrier_cells:
                    if ag[0, r, c] == 0:
                        eff_b[r, c] = False
        return int((ag[0] >= 1).sum() - aff18.sum())

    base48 = _run_48([], 1)
    # Build an approximate downwind curved barrier wrapping the t=18 fire front (radius 4..5 cells to the SW/S/W/E).
    ys_b, xs_b = np.where(aff18)
    cy, cx = float(ys_b.mean()), float(xs_b.mean())
    ring_cands = []
    for r in range(GRID_H):
        for c in range(GRID_W):
            if terrain.burnable[r, c] and not aff18[r, c]:
                d = np.hypot(r - cy, c - cx)
                # Count neighbors in aff18
                if 2.0 <= d <= 11.0:
                    ring_cands.append((abs(d - 8.5), r, c))
    ring_cands.sort()
    # Select closest shell at r~8.5 around fire centroid (testing 6, 12, 30, 59 cells!).
    # Wait: full closed ring at radius ~8.5 requires 2*pi*8.5 ~ 53 cells! Check EXACT closed ring of 59 cells!
    # Use distance transform from aff18 so barrier forms a tight 1-cell-thick shell!
    from scipy.ndimage import distance_transform_edt
    dist_from_fire = distance_transform_edt(~aff18)
    # A 1-cell-thick ring at distance in [1.0, 2.0) vs [2.0, 3.0) vs [3.0, 4.0) (wait: 8-neighbor needs 2-cell thickness OR exact 4-connected barrier! An 8-neighbor diagonal jump crosses a 1-cell 8-connected line? Yes! Needs 4-connected closed shell!).
    # Actually 4-connected shell of radius R has ~4*R cells! Let's measure the exact count & cells saved at shell d=3, 4, 5!
    from scipy.ndimage import binary_dilation
    s_4 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)
    s_8 = np.ones((3, 3), dtype=bool)
    cur = aff18.copy()
    shell_results = {}
    for k_dil in (1, 2, 3, 4):
        nxt = binary_dilation(cur, structure=s_8)
        # 4-connected perimeter needed to block 8-neighbor diagonal jumps is binary_dilation(cur, s_8) & ~cur!
        ring = nxt & (~cur) & terrain.burnable
        rc_list = [tuple(x) for x in np.argwhere(ring)]
        cur = nxt
        if len(rc_list) <= 59:
            saved_ring = base48 - _run_48(rc_list, 1)
            shell_results[f"closed_ring_d{k_dil}_instant_t19"] = {"cells_used": len(rc_list), "saved_cells_48ticks": saved_ring, "pct_reduction": 100.0 * saved_ring / max(1, base48)}
        else:
            # Truncated to 59 cells (best arc on active windward/downwind side)
            rc_trunc = rc_list[:59]
            saved_trunc = base48 - _run_48(rc_trunc, 1)
            shell_results[f"partial_ring_d{k_dil}_59cells_t19"] = {"ring_full_size": len(rc_list), "cells_used": 59, "saved_cells_48ticks": saved_trunc, "pct_reduction": 100.0 * saved_trunc / max(1, base48)}

    # Check exact timing: CAN 6 units physically build a closed ring around t=18 fire before t=18+arrival?
    # t=18 fire already has 170 affected cells; closest rock/edge; travel time from corners!
    min_tt_to_d2 = [
        {"unit_id": u.unit_id, "min_travel_ticks_to_t18_front": int(min(_travel_ticks(u.pos, (int(r), int(c)), u.speed_m_per_min)[0] for r, c in np.argwhere(aff18)))}
        for u in units_init
    ]
    # Also test exact 59-cell barrier starting at t=18+4=22 (realistic earliest arrival of fast units!)
    d1_ring_full = [tuple(x) for x in np.argwhere(binary_dilation(aff18, structure=s_8) & (~aff18) & terrain.burnable)]
    d1_saved_t19 = base48 - _run_48(d1_ring_full, 1)
    d1_saved_t22 = base48 - _run_48(d1_ring_full, 4)

    oracle_summary = {
        "disclaimer": "RETROSPECTIVE NON-CAUSAL CAL01-TRUTH DIAGNOSIS ONLY. Never used inside causal planners.",
        "t18_affected_cells": int(aff18.sum()),
        "no_intervention_new_burned_18_to_66_cells": base48,
        "d1_8conn_ring_size_cells": len(d1_ring_full),
        "d1_ring_placed_instant_t19_saved": d1_saved_t19,
        "d1_ring_placed_at_t22_saved": d1_saved_t22,
        "min_travel_ticks_to_t18_front": min_tt_to_d2,
        "shell_experiments": shell_results,
    }
    print("ORACLE (18->66, 48 ticks, non-causal):", json.dumps(oracle_summary, indent=2))

    # Check if there is a HUGE containment opportunity with timely 1-cell barriers + multi-cell scheduling!
    out_payload = {
        "feasibility_by_checkpoint": feasibility_by_ck,
        "exact_small_instance_reference": exact_ref,
        "non_causal_oracle_diagnosis": oracle_summary,
    }
    (OUT_DIR / "feasibility_results.json").write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    np.savez_compressed(OUT_DIR / "feasibility_maps.npz", **maps_out)
    print(f"Saved {OUT_DIR / 'feasibility_results.json'} and feasibility_maps.npz")


if __name__ == "__main__":
    main()
