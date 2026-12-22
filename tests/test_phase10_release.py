"""Phase 10 final release compliance, profile separation, and API integration tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fireline.blackout.api import router as blackout_router
from fireline.release_profiles import (
    SELECTED_SUBMISSION_PATH,
    SELECTED_SUBMISSION_SHA256,
    assert_compatible_profile_combination,
    get_release_profiles_payload,
)


def test_release_profiles_separation_and_compatibility_guards():
    payload = get_release_profiles_payload()
    assert payload["selected_blackout_profile"] == "mission_calibrated_blackout"
    assert payload["generalized_research_profile"] == "generalized_observability"
    profiles = payload["profiles"]
    assert set(profiles.keys()) == {
        "mission_calibrated_blackout",
        "generalized_observability",
        "production_core_fireline",
        "experimental_and_archived",
    }
    bo = profiles["mission_calibrated_blackout"]
    assert bo["reconstruction"]["config_id"] == "F_full_uncertainty"
    assert bo["containment"]["fast"]["policy"] == "v2_candidate_gen_only"
    assert bo["containment"]["strategic"]["policy"] == "v2_marginal_expected"
    assert bo["containment"]["strategic"]["allow_multiperiod"] is True
    assert bo["submission_artifact"]["path"] == SELECTED_SUBMISSION_PATH
    assert bo["submission_artifact"]["sha256"] == SELECTED_SUBMISSION_SHA256
    assert bo["submission_artifact"]["blind_ground_truth_used"] is False
    assert bo["submission_artifact"]["blind_accuracy_claimed"] is False

    gen = profiles["generalized_observability"]
    assert gen["selected_method"] == "E_effective_n_weighted"
    assert gen["blackout_bundle_used_for_training_or_tuning"] is False

    # Valid combinations succeed; cross-profile mixing raises ValueError!
    assert_compatible_profile_combination("mission_calibrated_blackout", "v2_candidate_gen_only")
    assert_compatible_profile_combination("mission_calibrated_blackout", "v2_marginal_expected")
    assert_compatible_profile_combination("generalized_observability", "generalized_fast")
    with pytest.raises(ValueError):
        assert_compatible_profile_combination("mission_calibrated_blackout", "generalized_fast")
    with pytest.raises(ValueError):
        assert_compatible_profile_combination("generalized_observability", "v2_candidate_gen_only")


def test_api_exposes_release_profiles_and_selected_blackout_tiers():
    mini = FastAPI()
    mini.include_router(blackout_router)
    client = TestClient(mini)

    rp = client.get("/api/v1/blackout/release-profiles")
    assert rp.status_code == 200
    body = rp.json()
    assert body["selected_blackout_profile"] == "mission_calibrated_blackout"
    assert body["profiles"]["generalized_observability"]["selected_method"] == "E_effective_n_weighted"

    # Selected fast containment tier (v2_candidate_gen_only)
    rf = client.post(
        "/api/v1/blackout/contain/plan",
        json={"scenario_id": "CAL01", "cutoff_step": 18, "policy": "v2_candidate_gen_only"},
    )
    assert rf.status_code == 200
    df = rf.json()
    assert df["execution_profile"] == "mission_calibrated_blackout"
    assert df["model_id"] == "phase1_F_full_uncertainty"
    assert df["planner_tier"] == "fast_containment"
    assert df["constraint_violations"] == 0

    # Selected strategic tier metadata check (with 6-tick fast smoke run)
    rs = client.post(
        "/api/v1/blackout/contain/plan",
        json={
            "scenario_id": "CAL01",
            "cutoff_step": 18,
            "policy": "v2_marginal_expected",
            "horizon_ticks": 6,
            "allow_multiperiod": True,
        },
    )
    assert rs.status_code == 200
    ds = rs.json()
    assert ds["planner_tier"] == "strategic_planning"
    assert ds["constraint_violations"] == 0

    # Incompatible cross-profile policy rejected cleanly with 422
    rb = client.post(
        "/api/v1/blackout/contain/plan",
        json={"scenario_id": "CAL01", "cutoff_step": 18, "policy": "generalized_fast"},
    )
    assert rb.status_code == 422


def test_compliance_verification_and_all_preserved_artifacts():
    ver = json.loads(Path("reports/phase_10/compliance_verification.json").read_text(encoding="utf-8"))
    assert ver["all_compliance_gates_passed"] is True
    assert ver["schema_checks"]["row_count"] == 40960
    assert ver["schema_checks"]["rock_all_zero_ok"] is True
    assert ver["no_blind_truth_present_ok"] is True
    assert ver["resource_checks"]["exact_six_units_ok"] is True
    assert hashlib.sha256(Path(SELECTED_SUBMISSION_PATH).read_bytes()).hexdigest().upper() == SELECTED_SUBMISSION_SHA256
    for rel, exp_sha in ver["preserved_artifacts_sha256"].items():
        assert hashlib.sha256(Path(rel).read_bytes()).hexdigest().upper() == exp_sha
