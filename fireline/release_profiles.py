"""Canonical FIRELINE Phase 10 release-profile registry and compatibility guards.

Cleanly separates:
1. `mission_calibrated_blackout` — Selected official THE BLACKOUT configuration
   (Phase 1 Bayesian assimilation + Phase 1 stochastic forecasting + Phase 2
   `v2_candidate_gen_only` fast containment & `v2_marginal_expected` multi-period
   strategic planning; exact official `U1-U6` constraints).
2. `generalized_observability` — General-purpose Phase 9.2 robust Bayesian
   regime-adaptive engine (`E_effective_n_weighted`; zero BLACKOUT fitting) with
   opt-in CONTAIN `generalized_fast`.
3. `production_core_fireline` — Unchanged core platform defaults (Phase 2.1 CA,
   REACT `phase3_v1` / `phase52_v4`, rolling MILP).
4. `experimental_and_archived` — Preserved research baselines and superseded runs.
"""

from __future__ import annotations

from typing import Any

SELECTED_SUBMISSION_PATH = "outputs/blackout/blackout_submission.csv"
SELECTED_SUBMISSION_SHA256 = "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"

BLACKOUT_PLANNER_TIERS: dict[str, dict[str, Any]] = {
    "fast_containment": {
        "policy": "v2_candidate_gen_only",
        "horizon_ticks": 6,
        "allow_multiperiod": False,
        "benchmark_note": "CAL01 Table A (60-min): +8.72 cells avoided vs +0.42 Phase 1 rolling MILP (~53 ms, 0 violations).",
    },
    "strategic_planning": {
        "policy": "v2_marginal_expected",
        "horizon_ticks": 12,
        "allow_multiperiod": True,
        "benchmark_note": "CAL01 Table B (120-min multi-period): +40.95 cells avoided (~8.7 s offline, 0 violations).",
    },
    "default_compat": {
        "policy": "predictive_uncertainty_aware",
        "horizon_ticks": 6,
        "allow_multiperiod": False,
        "benchmark_note": "Retained existing API default for backward compatibility.",
    },
}

RELEASE_PROFILES: dict[str, dict[str, Any]] = {
    "mission_calibrated_blackout": {
        "profile_id": "mission_calibrated_blackout",
        "status": "selected_blackout_submission",
        "rule_basis": "Official PS1_THE_BLACKOUT_Participant_Release.pdf permits labelled CAL01 development and supplied datasets (confirmed as governing rules; no separate formal endorsement claimed).",
        "reconstruction": {
            "component": "Phase 1 Bayesian state assimilation",
            "config_id": "F_full_uncertainty",
            "config_path": "artifacts/blackout/frozen_inference_config.json",
            "parameters": {"burn_duration": 5, "rate_scale": 0.5, "obs_weight": 1.8, "max_step_llr": 4.0},
        },
        "forecasting": {
            "component": "Phase 1 stochastic forecast model",
            "ensemble_size": 256,
            "seed": 2026,
            "wind_forecast": "causal_persistence",
            "cal01_metrics": {"mean_brier": 0.0512, "mean_log_loss": 0.2017, "mean_ap": 0.5227, "mean_roc_auc": 0.9199},
        },
        "containment": {
            "fast": BLACKOUT_PLANNER_TIERS["fast_containment"],
            "strategic": BLACKOUT_PLANNER_TIERS["strategic_planning"],
            "api_default_preserved": "predictive_uncertainty_aware",
        },
        "resource_semantics": {
            "source": "datasets/blackout/raw/core_reference/resources.csv",
            "units": ["U1", "U2", "U3", "U4", "U5", "U6"],
            "grid": "64x64 @ 100m, 10-min step",
            "replenishment_allowed": False,
            "extra_units_allowed": False,
        },
        "submission_artifact": {
            "path": SELECTED_SUBMISSION_PATH,
            "rows": 40960,
            "sha256": SELECTED_SUBMISSION_SHA256,
            "blind_ground_truth_used": False,
            "blind_accuracy_claimed": False,
        },
        "compatible_forecast_models": ["phase1_F_full_uncertainty"],
    },
    "generalized_observability": {
        "profile_id": "generalized_observability",
        "status": "general_purpose_research_engine",
        "engine": "Phase 9.2 robust Bayesian regime-adaptive engine",
        "config_id": "fireline_phase9_2_robust_bayes_v1",
        "selected_method": "E_effective_n_weighted",
        "config_path": "artifacts/phase_9_2/frozen_configuration.json",
        "inference_classification": "tempered Kish effective-sample-size power-posterior with tridiagonal Markov switching (not exact Bayes)",
        "blackout_bundle_used_for_training_or_tuning": False,
        "opt_in_contain": "generalized_fast",
        "resource_semantics": "configurable heterogeneous fleet (not restricted to BLACKOUT U1-U6 unless loaded via mission adapter)",
        "compatible_forecast_models": ["fireline_phase9_2_robust_bayes_v1"],
    },
    "production_core_fireline": {
        "profile_id": "production_core_fireline",
        "status": "preserved_production_default",
        "physics_engine": "Phase 2.1 anisotropic cellular automata",
        "react_archive": "releases/phase3_v1.zip",
        "integration_archive": "releases/phase52_v4.zip",
        "phase6_archive": "releases/fireline_phase6_integration.zip",
        "default_contain_planner": "rolling MILP (both dispatch)",
        "locked_2024_holdout_touched": False,
    },
    "experimental_and_archived": {
        "profile_id": "experimental_and_archived",
        "status": "archived_do_not_submit_as_primary",
        "artifacts": [
            {"id": "phase_9_generalized_v1", "path": "outputs/blackout_generalized/blackout_submission.csv", "note": "PyroStack 2019 logistic negative cross-domain baseline (AUC=0.5001)"},
            {"id": "phase_9_1_multiregime_v1", "path": "outputs/blackout_phase_9_1/blackout_submission.csv", "note": "Superseded unnormalized batch-LL multi-regime run (Brier=0.0993)"},
            {"id": "phase_9_2_blind_eval_only", "path": "outputs/blackout_phase_9_2/blackout_submission.csv", "note": "Preserved zero-BLACKOUT-fitting evaluation output (Brier=0.0907, LL=0.7889)"},
            {"id": "phase_2_cvar_variant", "policy": "blackout_predictive_contain_v2", "note": "Opt-in CVaR_80 variant; slightly trailed expected marginal value"},
            {"id": "phase_1_rolling_milp", "policy": "rolling_milp_fixed6", "note": "Legacy Phase 1 baseline (+0.42 cells vs +8.72 v2 fast)"},
            {"id": "phase_8_2_rl_pilot", "path": "reports/phase_8_2", "note": "Preserved Maskable PPO feasibility pilot"},
        ],
    },
}

_BLACKOUT_COMPATIBLE_POLICIES = frozenset({
    "none",
    "rolling_milp_fixed6",
    "predictive_single_state",
    "predictive_uncertainty_aware",
    "nearest_feasible",
    "v2_candidate_gen_only",
    "v2_multiperiod_only",
    "v2_marginal_expected",
    "blackout_predictive_contain_v2",
})
_GENERALIZED_COMPATIBLE_POLICIES = frozenset({
    "none",
    "rolling",
    "predictive_rollout_v1",
    "generalized_fast",
    "generalized_marginal",
    "generalized_strategic",
})


def assert_compatible_profile_combination(profile_id: str, planner_policy: str) -> None:
    """Guard against mixing incompatible forecast profiles and planner/resource semantics."""
    if profile_id == "mission_calibrated_blackout":
        if planner_policy not in _BLACKOUT_COMPATIBLE_POLICIES:
            raise ValueError(
                f"Planner {planner_policy!r} is incompatible with mission_calibrated_blackout "
                f"(fixed official U1-U6 semantics); allowed: {sorted(_BLACKOUT_COMPATIBLE_POLICIES)}"
            )
    elif profile_id == "generalized_observability":
        if planner_policy not in _GENERALIZED_COMPATIBLE_POLICIES:
            raise ValueError(
                f"Planner {planner_policy!r} is incompatible with generalized_observability "
                f"(heterogeneous non-BLACKOUT semantics); allowed: {sorted(_GENERALIZED_COMPATIBLE_POLICIES)}"
            )
    else:
        raise ValueError(f"Unknown or non-executable profile_id: {profile_id!r}")


def get_release_profiles_payload() -> dict[str, Any]:
    """Return JSON-serializable release profile payload for backend/frontend discovery."""
    return {
        "release": "phase_10_final_integration",
        "selected_blackout_profile": "mission_calibrated_blackout",
        "generalized_research_profile": "generalized_observability",
        "profiles": RELEASE_PROFILES,
        "disclaimer": "Synthetic research benchmark only; not validated operational firefighting software.",
    }
