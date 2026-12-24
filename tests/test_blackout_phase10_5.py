"""Phase 10.5 final verification tests for BLACKOUT causality, orientation, profiles, and integrity."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from fireline.blackout.api import _build_wind_vectors, _load_runtime
from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import ALL_SCENARIOS, CHECKPOINTS, OUTPUTS_DIR, cell_id_to_rc, rc_to_cell_id
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.release_profiles import (
    SELECTED_SUBMISSION_PATH,
    SELECTED_SUBMISSION_SHA256,
    assert_compatible_profile_combination,
)

ROOT = Path(__file__).resolve().parents[1]


def test_blackout_submission_integrity_and_schema() -> None:
    sub_path = ROOT / SELECTED_SUBMISSION_PATH
    assert sub_path.is_file()
    digest = hashlib.sha256(sub_path.read_bytes()).hexdigest().upper()
    assert digest == SELECTED_SUBMISSION_SHA256

    df = pd.read_csv(sub_path)
    assert len(df) == 40960
    assert list(df.columns) == [
        "scenario_id", "cutoff_step", "cell_id", "burning_now", "affected_now", "new_affected_3", "new_affected_6"
    ]
    assert sorted(df["scenario_id"].unique().tolist()) == ["BLIND01", "BLIND02"]
    assert sorted(df["cutoff_step"].unique().tolist()) == list(CHECKPOINTS)
    assert not df.isna().any().any()
    for col in ("burning_now", "affected_now", "new_affected_3", "new_affected_6"):
        assert (df[col] >= -1e-9).all() and (df[col] <= 1.0 + 1e-9).all()
    assert (df["burning_now"] <= df["affected_now"] + 1e-6).all()
    assert (df["new_affected_3"] <= df["new_affected_6"] + 1e-6).all()
    assert (df["new_affected_6"] + df["affected_now"] <= 1.0 + 1e-5).all()


def test_blackout_coordinate_orientation_and_wind_vectors() -> None:
    assert cell_id_to_rc("C0000") == (0, 0)
    assert cell_id_to_rc("C2015") == (31, 31)
    assert cell_id_to_rc("C4095") == (63, 63)
    assert rc_to_cell_id(31, 31) == "C2015"

    cases = [
        (0.0, 5.0, 0.0, 180.0),    # Northward (+v): TO 0, FROM 180
        (5.0, 0.0, 90.0, 270.0),   # Eastward (+u): TO 90, FROM 270
        (0.0, -5.0, 180.0, 0.0),   # Southward (-v): TO 180, FROM 0
        (-5.0, 0.0, 270.0, 90.0),  # Westward (-u): TO 270, FROM 90
    ]
    for u, v, exp_to, exp_from in cases:
        vecs = _build_wind_vectors(np.full((64, 64), u), np.full((64, 64), v), step=64)
        assert len(vecs) == 1
        assert abs(vecs[0]["to_deg"] - exp_to) < 0.05
        assert abs(vecs[0]["from_deg"] - exp_from) < 0.05
        assert abs(vecs[0]["speed_ms"] - 5.0) < 0.05


def test_blackout_strict_temporal_causality_perturbation() -> None:
    """Altering or dropping ALL unavailable/future packets MUST produce bit-identical state & forecast."""
    rt = _load_runtime()
    cfg = rt["cfg"]
    store = rt["store"]

    def _run(s, scen: str, ck: int):
        pkts = s.get_available_packets(scen, ck)
        assim = assimilate_state(
            pkts, rt["terrain"], rt["tmodel"], rt["smodel"],
            burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            use_observations=cfg["use_observations"], use_reliability=cfg["use_reliability"],
            use_delayed=cfg["use_delayed"], use_robust_weather=cfg["use_robust_weather"],
            use_trend_forecast=cfg["use_trend_forecast"],
        )
        fc = generate_paired_forecast(
            assim, rt["terrain"], rt["tmodel"],
            n_ensemble=64, use_uncertainty=True, rate_scale=cfg["rate_scale"], seed=cfg["seed"],
        )
        return assim, fc

    a_ref, f_ref = _run(store, "BLIND01", 30)
    a_drop, f_drop = _run(store.with_perturbed_unavailable("BLIND01", 30, drop_all=True), "BLIND01", 30)
    a_pert, f_pert = _run(store.with_perturbed_unavailable("BLIND01", 30, drop_all=False), "BLIND01", 30)

    assert np.allclose(a_ref.obs_count_map, a_drop.obs_count_map)
    assert np.allclose(f_ref.burning_now, f_drop.burning_now, atol=1e-12)
    assert np.allclose(f_ref.affected_now, f_pert.affected_now, atol=1e-12)
    assert np.allclose(f_ref.new_affected_3, f_pert.new_affected_3, atol=1e-12)
    assert np.allclose(f_ref.new_affected_6, f_pert.new_affected_6, atol=1e-12)


def test_blackout_profile_separation_and_api_refinements() -> None:
    assert_compatible_profile_combination("mission_calibrated_blackout", "v2_candidate_gen_only")
    assert_compatible_profile_combination("mission_calibrated_blackout", "v2_marginal_expected")
    assert_compatible_profile_combination("generalized_observability", "generalized_fast")
    with pytest.raises(ValueError):
        assert_compatible_profile_combination("mission_calibrated_blackout", "rolling")
    with pytest.raises(ValueError):
        assert_compatible_profile_combination("generalized_observability", "v2_candidate_gen_only")

    app = create_app(max_workers=1)
    with TestClient(app) as client:
        st = client.get("/api/v1/blackout/state/BLIND01/42").json()
        assert st["execution_profile"] == "mission_calibrated_blackout"
        assert st["burnable_observed_cells"] + st["burnable_unobserved_cells"] == st["burnable_total_cells"]
        assert len(st["wind_vectors"]) == 16
        assert st["wind_summary"]["speed_ms"] > 0

        # Tactical (6 ticks / 60 min)
        tac = client.post(
            "/api/v1/blackout/contain/plan",
            json={"scenario_id": "CAL01", "cutoff_step": 42, "policy": "v2_candidate_gen_only", "horizon_ticks": 6, "allow_multiperiod": False},
        ).json()
        assert tac["planner_tier"] == "fast_containment"
        assert tac["constraint_violations"] == 0
        assert tac["resource_semantics"] == "fixed_official_U1_U6_no_replenishment"
        assert len(tac["unit_states_after"]) == 6

        # Strategic (12 ticks / 120 min)
        strat = client.post(
            "/api/v1/blackout/contain/plan",
            json={"scenario_id": "CAL01", "cutoff_step": 42, "policy": "v2_marginal_expected", "horizon_ticks": 12, "allow_multiperiod": True},
        ).json()
        assert strat["planner_tier"] == "strategic_planning"
        assert strat["constraint_violations"] == 0
        assert len(strat["unit_states_after"]) == 6
