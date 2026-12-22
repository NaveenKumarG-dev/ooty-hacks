"""Independent checks for the synthetic-only Phase 8.2 pilot outputs."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from sb3_contrib import MaskablePPO
from sb3_contrib.common.maskable.utils import get_action_masks

from fireline.contain.rl_env import ContainmentPlannerEnv
from fireline.contain.scenarios import SYNTH, build
from fireline.contain.simulation import Settings
from fireline.predictive.forecast import Predictor


EXPECTED_HASHES = {
    Path("releases/phase52_v4.zip"): "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346",
    Path("releases/phase3_v1.zip"): "5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf",
}
EXPECTED_POLICIES = {
    "no_intervention",
    "physics_only",
    "greedy",
    "rolling_milp",
    "nearest",
    "random_feasible",
    "rl_assisted",
}
MODEL_ROOT = Path("artifacts/models/phase3_v1")
PILOT_ROOT = Path("reports/phase_8_2/pilot")


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_conservation_and_reward() -> None:
    case = build("slow", None, Settings(horizon=12, interval=2))
    env = ContainmentPlannerEnv([case])
    env.reset(seed=2026, options={"case_index": 0})
    for decision in range(6):
        sim = env.simulation
        if sim is None:
            raise RuntimeError("Missing simulator after reset")
        before_cells = int(np.count_nonzero(sim.env.burned_or_burning_mask))
        before_contacts = sim.violations
        valid_cells = max(1, int(np.count_nonzero(sim.env.valid_mask)))
        action = decision % len(env.ACTIONS)
        _, reward, terminated, truncated, info = env.step(action)
        sim = env.simulation
        if sim is None:
            raise RuntimeError("Missing simulator after a transition")
        after_cells = int(np.count_nonzero(sim.env.burned_or_burning_mask))
        expected = -(after_cells - before_cells) / valid_cells
        expected -= 2 * (sim.violations - before_contacts)
        if not np.isclose(reward, expected, rtol=0, atol=1e-12):
            raise AssertionError("Reward does not match independently counted fire area and contacts")
        targets = [a.task.target for a in sim.units.values() if a.task is not None]
        if len(targets) != len(set(targets)):
            raise AssertionError("Two agents hold the same active target")
        for action_type, initial in sim.initial.items():
            balance = sim.depot[action_type]
            for agent in sim.units.values():
                spec = ContainmentPlannerEnv._require_spec(agent)
                if spec.action == action_type:
                    balance += agent.stock + agent.consumed
                    if agent.task is not None and agent.task.action == "refill":
                        balance += agent.task.quantity
            if balance != initial:
                raise AssertionError(f"Resource conservation failed for {action_type}")
            if any(
                not 0 <= agent.stock <= ContainmentPlannerEnv._require_spec(agent).capacity
                for agent in sim.units.values()
            ):
                raise AssertionError("An agent holds an invalid payload quantity")
        if terminated or truncated:
            break
        if not info["action_mask"] or not any(info["action_mask"]):
            raise AssertionError("Action mask excluded every action")


def verify_loaded_policy_replay(condition: str, expected_actions: list[int], seed: int) -> None:
    predictor = Predictor(MODEL_ROOT) if condition == "with_react" else None
    case_name = "inaccessible"
    case = build(case_name, predictor, Settings())
    model_path = PILOT_ROOT / f"maskable_ppo_{condition}.zip"
    model = MaskablePPO.load(model_path, device="cpu")
    env = ContainmentPlannerEnv([case])
    obs, _ = env.reset(seed=seed, options={"case_index": 0})
    actual = []
    while True:
        action, _ = model.predict(
            obs,
            action_masks=get_action_masks(env),
            deterministic=True,
        )
        action_index = int(np.asarray(action).reshape(-1)[0])
        actual.append(action_index)
        obs, _, terminated, truncated, _ = env.step(action_index)
        if terminated or truncated:
            break
    if actual != expected_actions:
        raise AssertionError(f"Saved {condition} policy did not reproduce its recorded actions")


def main() -> None:
    root = Path.cwd()
    for relative, expected in EXPECTED_HASHES.items():
        actual = digest(root / relative)
        if actual != expected:
            raise AssertionError(f"Frozen artifact checksum changed: {relative}")

    manifest = json.loads((root / "reports/phase_8_2/SCENARIO_MANIFEST.json").read_text())
    train_names = manifest["training_scenarios"]
    validation_names = manifest["validation_scenarios"]
    if set(train_names) & set(validation_names):
        raise AssertionError("Training and validation scenario labels overlap")
    if set(train_names + validation_names) - set(SYNTH):
        raise AssertionError("Manifest contains a non-synthetic scenario")

    results = json.loads((root / PILOT_ROOT / "results.json").read_text())
    with (root / PILOT_ROOT / "matched_scenarios.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        rows = list(csv.DictReader(handle))
    expected_row_count = 2 * len(validation_names) * len(EXPECTED_POLICIES)
    if len(rows) != expected_row_count or results["evaluation_rows"] != expected_row_count:
        raise AssertionError("Matched evaluation panel has an unexpected size")
    grouped = {}
    for row in rows:
        grouped.setdefault((row["condition"], row["scenario"]), {})[row["policy"]] = row
        if row["scenario"] not in SYNTH:
            raise AssertionError("Evaluation includes a non-synthetic scenario")
    if any(set(group) != EXPECTED_POLICIES for group in grouped.values()):
        raise AssertionError("A scenario is missing a matched policy")

    baseline_values = {}
    for (condition, scenario), group in grouped.items():
        baseline = group["no_intervention"]
        baseline_burned = float(baseline["burned_km2"])
        baseline_values.setdefault(scenario, []).append(baseline_burned)
        for policy, row in group.items():
            expected_avoided = baseline_burned - float(row["burned_km2"])
            if not np.isclose(float(row["avoided_km2"]), expected_avoided, atol=1e-12):
                raise AssertionError(f"Paired area avoidance mismatch: {condition}/{scenario}/{policy}")
    if any(not np.isclose(v[0], v[1], atol=1e-12) for v in baseline_values.values()):
        raise AssertionError("No-intervention trajectories differ between forecast conditions")
    for scenario in validation_names:
        case = build(scenario, None, Settings())
        sim = case.start("aniso", "none")
        for step in range(case.settings.horizon):
            sim.step(ContainmentPlannerEnv._weather_at(step, case))
        counted_area = int(np.count_nonzero(sim.env.burned_or_burning_mask)) * 0.01
        recorded_area = float(grouped[("no_react", scenario)]["no_intervention"]["burned_km2"])
        if not np.isclose(counted_area, recorded_area, rtol=0, atol=1e-12):
            raise AssertionError(f"Independently counted no-intervention area differs: {scenario}")

    trace_path = root / PILOT_ROOT / "event_traces.jsonl"
    allowed_events = {
        "task_dispatched",
        "unit_moved",
        "route_replanned",
        "service_started",
        "task_completed",
        "task_aborted",
        "planning_cycle",
        "fire_contact",
        "unit_unavailable",
        "containment_confirmed",
    }
    trace_count = 0
    with trace_path.open(encoding="utf-8") as handle:
        for line in handle:
            event = json.loads(line)
            trace_count += 1
            if event["event_type"] not in allowed_events:
                raise AssertionError(f"Unknown trace event: {event['event_type']}")
            if event["scenario"] not in SYNTH:
                raise AssertionError("Event trace includes a non-synthetic scenario")
            if event["event_type"] == "task_aborted" and not event["reason"]:
                raise AssertionError("Aborted task has no diagnostic reason")
    if trace_count != results["event_trace_events"]:
        raise AssertionError("Event trace count differs from the saved result summary")

    train_rows = {row["condition"]: row for row in results["training"]}
    policy_checks = []
    for condition in ("no_react", "with_react"):
        record = train_rows[condition]
        model_path = root / record["model_file"]
        if digest(model_path) != record["model_sha256"]:
            raise AssertionError(f"Trained model hash mismatch: {condition}")
        candidate = next(
            row
            for row in rows
            if row["condition"] == condition
            and row["scenario"] == "inaccessible"
            and row["policy"] == "rl_assisted"
        )
        expected_actions = json.loads(candidate["actions"])
        verify_loaded_policy_replay(
            condition, expected_actions, manifest["validation_reset_seeds"][0]
        )
        policy_checks.append(condition)

    verify_conservation_and_reward()
    report = {
        "status": "pass",
        "frozen_archives": {str(path): "sha256 verified" for path in EXPECTED_HASHES},
        "training_validation_scenarios": "synthetic-only and label-disjoint",
        "matched_episode_rows": len(rows),
        "matched_area_avoidance": "recomputed from saved per-scenario burned areas",
        "no_intervention_react_match": "verified",
        "event_trace_rows": trace_count,
        "saved_policy_action_replay": policy_checks,
        "resource_conservation_and_reward": "independently recomputed on synthetic episode",
        "dataset_access": "no dataset path is opened by this verifier",
        "2024_holdout": "not accessed",
        "independent_evaluation_claim": False,
    }
    destination = root / PILOT_ROOT / "independent_verification.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
