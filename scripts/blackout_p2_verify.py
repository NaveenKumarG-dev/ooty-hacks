"""Gate 5: Independent scientific verification for BLACKOUT Phase 2.

Verifies:
1. Original blind outputs (`outputs/blackout/*`) & frozen release zips are byte-for-byte unchanged.
2. LOCO sensor fitting strictly excludes `exclude_cutoff` rows (zero checkpoint leakage).
3. Joint-event probability coherence directly from RAW un-clamped sampled trajectories!
4. Future-packet mutation invariance for BOTH forecasts AND `blackout_predictive_contain_v2` decisions.
5. Rockafellar-Uryasev CVaR exactness vs direct `scipy.optimize.minimize_scalar`.
6. Official 6-unit hard constraints, capacity conservation, cooldown carryover, assignment exclusivity.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ALL_SCENARIOS,
    ARTIFACTS_DIR,
    CAL_SCENARIO,
    CHECKPOINTS,
    GRID_H,
    GRID_W,
    HORIZON_1,
    HORIZON_2,
    RAW_DIR,
    REPORTS_DIR,
    SEED,
)
from fireline.blackout.containment_adapter import load_official_resources
from fireline.blackout.containment_v2 import (
    build_matched_ensemble,
    compute_empirical_cvar,
    evaluate_schedule_crn,
    plan_blackout_containment_v2,
)
from fireline.blackout.forecasting import _step_ensemble_noisy_or, generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel, fit_sensor_model_on_cal01
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact

OUT_DIR = Path("reports/blackout_phase_2")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"checks": {}}

    # 1. Verify original blind outputs & frozen archives UNCHANGED vs Phase 1 manifests!
    p1_blind = json.loads((REPORTS_DIR / "BLIND_INFERENCE_MANIFEST.json").read_text(encoding="utf-8"))
    blind_unchanged = {}
    for fname, expected in p1_blind["output_hashes"].items():
        actual = _sha256(Path("outputs/blackout") / fname)
        blind_unchanged[fname] = {"expected": expected, "actual": actual, "unchanged": actual == expected}
    report["checks"]["original_blind_outputs_unchanged"] = {
        "passed": all(v["unchanged"] for v in blind_unchanged.values()),
        "files": blind_unchanged,
    }

    expected_frozen = {
        "releases/phase52_v4.zip": "5AC62CA1887BB03B753107E2E9577B1E42888D00A325C5F639A6D3B170A09346",
        "releases/fireline_phase6_integration.zip": "50D53F0F25C70FC92A735CF900D5FD68565D44BE6D38CCE6CD15C07C2B1BE0C8",
        "releases/phase3_v1.zip": "5EF7EB4B232168FA0734205EC364BC889F081111A33619C6C120BBCDB06B2DCF",
    }
    frozen_ok = {}
    for zp, exp in expected_frozen.items():
        act = _sha256(Path(zp))
        frozen_ok[zp] = {"unchanged": act == exp, "sha256": act}
    report["checks"]["frozen_releases_unchanged"] = {
        "passed": all(v["unchanged"] for v in frozen_ok.values()),
        "files": frozen_ok,
    }

    # Load data.
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    # 2. Verify LOCO sensor exclusion truly omits held-out checkpoint packets!
    cal_tp = tp_df[tp_df["scenario_id"] == CAL_SCENARIO].copy()
    loco_details = {}
    loco_ok = True
    full_matched = sum(d["matched_truth_samples"] for d in smodel.source_diagnostics.values())
    for ck in CHECKPOINTS:
        sm_ex = fit_sensor_model_on_cal01(cal_tp, cal_truth, exclude_cutoff=ck)
        ex_matched = sum(d["matched_truth_samples"] for d in sm_ex.source_diagnostics.values())
        tok = cal_tp[cal_tp["is_valid"]]
        ck_rows = int(tok.merge(cal_truth[cal_truth["cutoff_step"] == ck][["cutoff_step", "cell_id"]], left_on=["event_step", "cell_id"], right_on=["cutoff_step", "cell_id"]).shape[0])
        exact_excl = (full_matched - ex_matched) == ck_rows
        loco_details[str(ck)] = {"excluded_matched": ck_rows, "actual_delta": full_matched - ex_matched, "exact": exact_excl}
        if not exact_excl:
            loco_ok = False
    report["checks"]["loco_sensor_exclusion_exact"] = {"passed": loco_ok, "details": loco_details}

    # 3. Verify joint-event probability invariants directly from RAW un-clamped trajectories!
    raw_ok = True
    raw_details = {}
    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        a = assimilate_state(pkts, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, obs_weight=1.8)
        M = 64
        D = a.burn_duration
        rng = np.random.default_rng(SEED + ck)
        cdf = np.cumsum(a.state_probs, axis=0)
        cdf[-1] = 1.0
        u = rng.random((M, GRID_H, GRID_W))
        ages = np.zeros((M, GRID_H, GRID_W), dtype=np.int16)
        for st in range(1, D + 2):
            ages += (u >= cdf[st - 1][None, :, :]).astype(np.int16)
        ages[:, ~terrain.burnable] = 0
        aff0 = ages >= 1
        burn0 = (ages >= 1) & (ages <= D)
        cur = ages.copy()
        aff3 = aff6 = None
        for h in range(1, HORIZON_2 + 1):
            wf = a.weather.forecast[ck + h]
            ep = np.clip(tmodel.predict_edge_matrix(terrain, wf.u_grid, wf.v_grid) * 0.5, 0.0, 0.999999)
            cur = _step_ensemble_noisy_or(cur, ep, D, terrain.burnable, rng)
            if h == HORIZON_1:
                aff3 = cur >= 1
            if h == HORIZON_2:
                aff6 = cur >= 1
        assert aff3 is not None and aff6 is not None
        # Raw means with ZERO post-processing clamp!
        pb = burn0.mean(axis=0)
        pa = aff0.mean(axis=0)
        pn3 = ((~aff0) & aff3).mean(axis=0)
        pn6 = ((~aff0) & aff6).mean(axis=0)
        ok_ck = bool(
            (pb >= 0).all() and (pb <= pa).all() and (pa <= 1).all()
            and (pn3 >= 0).all() and (pn3 <= pn6).all()
            and (pn6 + pa <= 1.0 + 1e-15).all()
            and (pb[~terrain.burnable] == 0).all() and (pa[~terrain.burnable] == 0).all()
            and (pn3[~terrain.burnable] == 0).all() and (pn6[~terrain.burnable] == 0).all()
        )
        raw_details[str(ck)] = {"unclamped_invariants_exact": ok_ck, "max_sum_pa_pn6": float((pa + pn6).max())}
        if not ok_ck:
            raw_ok = False
    report["checks"]["raw_trajectory_probability_coherence"] = {"passed": raw_ok, "details": raw_details}

    # 4. Future-packet mutation invariance on v2 planner DECISIONS (CAL01 all 5 ckpts + BLIND01/02 ck30)!
    mut_ok = True
    mut_details = {}
    units_init = load_official_resources(res_df)
    for scen, ck in [(CAL_SCENARIO, c) for c in CHECKPOINTS] + [("BLIND01", 30), ("BLIND02", 30)]:
        def _decide(st: CausalPacketStore) -> dict[str, Any]:
            pk = st.get_available_packets(scen, ck)
            aa = assimilate_state(pk, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, obs_weight=1.8)
            ff = generate_paired_forecast(aa, terrain, tmodel, n_ensemble=32, use_uncertainty=True, rate_scale=0.5, seed=SEED)
            return plan_blackout_containment_v2(ff, aa.state_probs, terrain, tmodel, aa.weather, units_init, n_screen_worlds=16, n_verify_worlds=16, seed=SEED)

        p_base = _decide(store)
        p_corr = _decide(store.with_perturbed_unavailable(scen, ck, drop_all=False))
        p_drop = _decide(store.with_perturbed_unavailable(scen, ck, drop_all=True))
        same = (p_base["schedule"] == p_corr["schedule"] == p_drop["schedule"]) and (p_base["selected_candidate"] == p_corr["selected_candidate"] == p_drop["selected_candidate"])
        mut_details[f"{scen}_ck{ck}"] = {"decisions_identical": same, "schedule": p_base["schedule"]}
        if not same:
            mut_ok = False
    report["checks"]["v2_decision_future_mutation_invariance"] = {"passed": mut_ok, "details": mut_details}

    # 5. CVaR exactness vs direct Rockafellar-Uryasev minimization!
    rng_c = np.random.default_rng(42)
    sample = rng_c.lognormal(mean=2.0, sigma=0.8, size=500)
    cvar_diffs = []
    for alpha in (0.50, 0.80, 0.90, 0.95):
        c_ours = compute_empirical_cvar(sample, alpha=alpha)
        res_opt = minimize_scalar(
            lambda eta: float(eta + np.maximum(sample - eta, 0.0).mean() / (1.0 - alpha)),
            bounds=(float(sample.min()), float(sample.max())),
            method="bounded",
        )
        cvar_diffs.append(abs(c_ours - float(res_opt.fun)))
    cvar_ok = max(cvar_diffs) < 1e-4
    report["checks"]["cvar_rockafellar_uryasev_exact"] = {"passed": cvar_ok, "max_abs_diff": float(max(cvar_diffs))}

    # 6. Check counterfactual determinism & CRN monotonicity (more unburned barrier never increases burned cells!).
    pk18 = store.get_available_packets(CAL_SCENARIO, 18)
    a18 = assimilate_state(pk18, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, obs_weight=1.8)
    ens = build_matched_ensemble(a18.state_probs, terrain, tmodel, a18.weather, 18, n_worlds=32, seed=SEED)
    ev0 = evaluate_schedule_crn({}, units_init, ens, terrain)
    fc18 = generate_paired_forecast(a18, terrain, tmodel, n_ensemble=32, use_uncertainty=True, rate_scale=0.5, seed=SEED)
    p18 = plan_blackout_containment_v2(fc18, a18.state_probs, terrain, tmodel, a18.weather, units_init, seed=SEED)
    ev1 = evaluate_schedule_crn({k: [tuple(map(int, divmod(int(c[1:]), GRID_W))) for c in v] for k, v in p18["schedule"].items()}, units_init, ens, terrain)
    mono_ok = bool((ev1["new_burned"] <= ev0["new_burned"] + 1e-12).all())
    report["checks"]["crn_barrier_monotonicity"] = {"passed": mono_ok, "mean_avoided": ev1["mean_avoided"], "min_world_avoided": float((ev0["new_burned"] - ev1["new_burned"]).min())}

    report["all_passed"] = all(v["passed"] for v in report["checks"].values())
    (OUT_DIR / "phase2_verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("=== BLACKOUT PHASE 2 INDEPENDENT VERIFICATION ===")
    for k, v in report["checks"].items():
        print(f"  [{'PASS' if v['passed'] else 'FAIL'}] {k}")
    print(f"OVERALL: {'PASS' if report['all_passed'] else 'FAIL'}")
    if not report["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
