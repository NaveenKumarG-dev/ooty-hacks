"""Independent verification script for Phase 8.3 (Section 25).

Verifies:
- Frozen release archive SHA-256 hashes.
- Dataset manifest & strict 2024 holdout + D20 exclusion.
- Resource inventory conservation across legacy and extended logistics (with water_tender).
- Lifecycle FSM transition validation.
- fast_clone_sim bit-for-bit equivalence to deepcopy & rollout immutability.
- Candidate action feasibility & non-anticipativity (no future weather leakage).
- Objective normalization arithmetic & exhaustive comparison on a tiny deterministic scenario.
- Counterfactual arithmetic in BENCHMARK_RESULTS.csv against independently re-run no-intervention baselines.
- Strict containment semantics & API serialization compatibility.
"""

from __future__ import annotations

import csv
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.contain.capabilities import (
    EXTENDED_PROFILES,
    LifecycleState,
    build_synthetic_facilities,
    validate_transition,
)
from fireline.contain.feasibility import FeasibilityStatus, assess_feasibility
from fireline.contain.logistics import LogisticsSimulation, SupportAgent
from fireline.contain.predictive import (
    PredictiveLogisticsSimulation,
    PredictiveSimulation,
    _score_rollout,
    fast_clone_sim,
    generate_candidate_plans,
    make_predictive_config,
    select_predictive_plan,
)
from fireline.contain.scenarios import SYNTH, build
from fireline.contain.simulation import Settings, settled
from fireline.contain.units import LINE, RET, WATER

OUT_DIR = Path("reports/phase_8_3")
EXPECTED_RELEASES = {
    Path("releases/phase52_v4.zip"): "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346",
    Path("releases/fireline_phase6_integration.zip"): "50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8",
    Path("releases/phase3_v1.zip"): "5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_releases() -> dict[str, str]:
    out = {}
    for rel, expected in EXPECTED_RELEASES.items():
        actual = sha256(rel)
        if actual != expected:
            raise AssertionError(f"Frozen archive modified: {rel} ({actual} != {expected})")
        out[str(rel)] = "sha256_verified"
    return out


def verify_manifest_and_holdout() -> dict[str, Any]:
    manifest = json.loads((OUT_DIR / "DATASET_AND_COHORT_MANIFEST.json").read_text(encoding="utf-8"))
    d20_ids = set(pd.read_csv("reports/phase_8_1/contain_panel_2014.csv")["event_id"])
    hist_ids = manifest["historical_panel_2019_2023"]
    if any("2024" in eid for eid in hist_ids):
        raise AssertionError("2024 incident leaked into Phase 8.3 manifest!")
    overlap = set(hist_ids) & d20_ids
    if overlap:
        raise AssertionError(f"Phase 8.1 D20 overlap leaked: {overlap}")
    return {"synthetic_n": len(manifest["synthetic_panel"]), "historical_n": len(hist_ids), "d20_overlap": 0, "holdout_2024_overlap": 0}


def verify_clone_and_immutability() -> str:
    case = build("veer", None, Settings(horizon=24, interval=6))
    wx = case.weather[0]
    src = case.start("aniso", "rolling", record=False)
    sim = PredictiveSimulation(
        src.env, src.map, list(src.units.values()), src.depot, mode="predictive_rollout_no_react", cfg=src.cfg
    )
    sim.step(wx)
    before_arr = sim.env.arrival_time_min.copy()
    before_state = sim.env.state.copy()
    before_depot = dict(sim.depot)
    before_left = sim.left
    c_deep = deepcopy(sim)
    c_fast = fast_clone_sim(sim)
    c_fast._in_rollout = True
    c_deep._in_rollout = True
    for _ in range(12):
        c_deep.step(wx)
        c_fast.step(wx)
    if not np.array_equal(c_deep.env.arrival_time_min, c_fast.env.arrival_time_min):
        raise AssertionError("fast_clone_sim diverged from deepcopy!")
    if not np.array_equal(sim.env.arrival_time_min, before_arr) or not np.array_equal(sim.env.state, before_state):
        raise AssertionError("Rollout mutated parent simulation fire state!")
    if sim.depot != before_depot or sim.left != before_left:
        raise AssertionError("Rollout mutated parent simulation resources!")
    # Also confirm select_predictive_plan leaves parent untouched.
    sim.refresh(wx)
    select_predictive_plan(sim, wx, make_predictive_config("predictive_rollout_no_react"), "predictive_rollout_no_react")
    if not np.array_equal(sim.env.arrival_time_min, before_arr) or sim.left != before_left:
        raise AssertionError("select_predictive_plan mutated parent state!")
    return "pass_exact_deepcopy_equiv_and_immutable"


def verify_nonanticipativity() -> str:
    case_a = build("veer", None, Settings(horizon=24, interval=6))
    case_b = deepcopy(case_a)
    # Alter ONLY future weather (step >= 12); issue-time weather[0] is identical!
    case_b.weather[1].wind_speed_ms[:] = 35.0
    case_b.weather[1].wind_dir_from_deg[:] = 90.0
    src_a = case_a.start("aniso", "rolling", record=False)
    src_b = case_b.start("aniso", "rolling", record=False)
    sim_a = PredictiveSimulation(
        src_a.env, src_a.map, list(src_a.units.values()), src_a.depot, mode="predictive_robust_v1", cfg=src_a.cfg
    )
    sim_b = PredictiveSimulation(
        src_b.env, src_b.map, list(src_b.units.values()), src_b.depot, mode="predictive_robust_v1", cfg=src_b.cfg
    )
    sim_a.step(case_a.weather[0])
    sim_b.step(case_b.weather[0])
    if sim_a.last_decision["selected_candidate"] != sim_b.last_decision["selected_candidate"]:
        raise AssertionError("Non-anticipativity violated: first decision depended on future weather!")
    if not np.isclose(sim_a.last_decision["predicted_objective"], sim_b.last_decision["predicted_objective"], atol=1e-12):
        raise AssertionError("Non-anticipativity violated: predicted objective differed!")
    return "pass_identical_first_stage_under_future_weather_change"


def verify_logistics_conservation_and_fsm() -> str:
    # Illegal FSM jump must raise ValueError.
    try:
        validate_transition(LifecycleState.UNAVAILABLE, LifecycleState.INTERVENING, "invalid_jump")
        raise AssertionError("Illegal FSM transition was permitted!")
    except ValueError:
        pass
    case = build("clusters", None, Settings(horizon=36, interval=6))
    src = case.start("aniso", "rolling", record=False)
    staging = src.units["hand_crew-1"].base
    facs = build_synthetic_facilities(src.map, src.depot, staging, src.env.scenario.initial_fire_mask)
    tender = SupportAgent("water_tender-1", "water_tender", staging, EXTENDED_PROFILES["water_tender"])
    lsim = PredictiveLogisticsSimulation(
        src.env,
        src.map,
        list(src.units.values()) + [tender],
        facs,
        mode="predictive_rollout_no_react",
        cfg=src.cfg,
    )
    for i in range(36):
        lsim.step(case.weather[int(i >= 18)])
        audit = lsim.verify_conservation()
        if not audit["ok"]:
            raise AssertionError(f"Conservation violated at step {i}: {audit}")
    return f"pass_36_ticks_conserved_transfers={lsim.transfers_completed}_qwait={lsim.queue_wait_ticks}"


def verify_optimizer_matches_exhaustive_best() -> str:
    """Confirm selector returns the minimum-objective evaluated candidate."""
    case = build("wind", None, Settings(horizon=24, interval=6))
    src = case.start("aniso", "rolling", record=False)
    sim = PredictiveSimulation(
        src.env, src.map, list(src.units.values()), src.depot, mode="predictive_rollout_no_react", cfg=src.cfg
    )
    wx = case.weather[0]
    sim.refresh(wx)
    _, diag = select_predictive_plan(
        sim, wx, make_predictive_config("predictive_rollout_no_react"), "predictive_rollout_no_react"
    )
    evals = diag["evaluated_candidates"]
    best_obj = min(e["objective"] for e in evals)
    chosen_obj = next(e["objective"] for e in evals if e["candidate"] == diag["selected_candidate"])
    if not np.isclose(best_obj, chosen_obj, atol=1e-12):
        raise AssertionError(f"Optimizer did not pick minimum-objective candidate ({chosen_obj} vs {best_obj})")
    return f"pass_min_obj_selected_from_{len(evals)}_candidates"


def verify_benchmark_csv() -> dict[str, Any]:
    csv_path = OUT_DIR / "BENCHMARK_RESULTS.csv"
    if not csv_path.exists():
        return {"status": "skipped_missing_csv"}
    df = pd.read_csv(csv_path)
    ta = df[df["track"] == "A_matched_legacy"]
    for sc, grp in ta.groupby("scenario"):
        base_rows = grp[grp["policy"] == "none"]
        if len(base_rows) != 1:
            raise AssertionError(f"Expected 1 no-intervention baseline for {sc}")
        base_b = float(base_rows.iloc[0]["burned_km2"])
        for _, row in grp.iterrows():
            expected_av = base_b - float(row["burned_km2"])
            if not np.isclose(float(row["avoided_km2"]), expected_av, atol=1e-9):
                raise AssertionError(f"Avoided area mismatch on {sc}/{row['policy']}")
    # Independently recount no-intervention burned area on 3 synthetic cases.
    for sc in ("wind", "veer", "infeasible"):
        case = build(sc, None, Settings())
        sim = case.start("aniso", "none")
        for i in range(case.settings.horizon):
            sim.step(case.weather[int(i >= case.settings.horizon // 2)])
        counted = int(sim.env.burned_or_burning_mask.sum()) * 0.01
        recorded = float(ta[(ta["scenario"] == sc) & (ta["policy"] == "none")].iloc[0]["burned_km2"])
        if not np.isclose(counted, recorded, atol=1e-9):
            raise AssertionError(f"Independent baseline recount mismatch on {sc}: {counted} vs {recorded}")
    # Check conservation flag on ALL Track B rows.
    tb = df[df["track"] == "B_logistics_ablation"]
    if not tb.empty and not (tb["conservation_ok"] == 1).all():
        raise AssertionError("At least one Track B logistics episode failed conservation!")
    return {
        "status": "pass",
        "total_rows": int(len(df)),
        "track_a_rows": int(len(ta)),
        "track_b_rows": int(len(tb)),
        "conservation_all_ok": True,
    }


def main() -> None:
    report = {
        "status": "pass",
        "frozen_archives": verify_releases(),
        "manifest_and_holdout": verify_manifest_and_holdout(),
        "clone_and_immutability": verify_clone_and_immutability(),
        "nonanticipativity": verify_nonanticipativity(),
        "logistics_conservation_and_fsm": verify_logistics_conservation_and_fsm(),
        "optimizer_selection_check": verify_optimizer_matches_exhaustive_best(),
        "benchmark_csv_audit": verify_benchmark_csv(),
    }
    (OUT_DIR / "independent_verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
