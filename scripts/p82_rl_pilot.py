"""Short synthetic-only Maskable PPO pilot for the existing CONTAIN simulator."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import torch
from sb3_contrib import MaskablePPO
from sb3_contrib.common.maskable.utils import get_action_masks
from stable_baselines3.common.monitor import Monitor

from fireline.contain.rl_env import ContainmentPlannerEnv
from fireline.contain.scenarios import Case, build
from fireline.contain.simulation import Settings
from fireline.predictive.forecast import Predictor


TRAIN_NAMES = ("slow", "wind", "veer", "clusters", "limited", "exhaustion", "assets")
VALIDATION_NAMES = (
    "inaccessible",
    "breach",
    "boundary",
    "outage",
    "infeasible",
    "pocket",
    "corridor",
)
ACTIONS = ContainmentPlannerEnv.ACTIONS
MODEL_ROOT = Path("artifacts/models/phase3_v1")


def build_cases(names: tuple[str, ...], predictor: Predictor | None) -> list[Case]:
    settings = Settings()
    return [build(name, predictor, settings) for name in names]


def _assert_matched_cases(left: list[Case], right: list[Case]) -> None:
    for a, b in zip(left, right, strict=True):
        if a.name != b.name or a.depot != b.depot or len(a.fleet) != len(b.fleet):
            raise RuntimeError("REACT conditions do not use matched resource scenarios")
        for field in ("initial_fire_mask", "fuel_code_40", "slope_deg", "elevation_m"):
            if not np.array_equal(getattr(a.scenario, field), getattr(b.scenario, field)):
                raise RuntimeError(f"REACT conditions differ in scenario field {field}")
        for field in ("slope", "valid", "roads", "water", "blocked", "assets"):
            if not np.array_equal(getattr(a.terrain, field), getattr(b.terrain, field)):
                raise RuntimeError(f"REACT conditions differ in terrain field {field}")
        for fa, fb in zip(a.fleet, b.fleet, strict=True):
            if (fa.id, fa.kind, fa.base, fa.stock, fa.spec) != (
                fb.id,
                fb.kind,
                fb.base,
                fb.stock,
                fb.spec,
            ):
                raise RuntimeError("REACT conditions differ in fleet or initial locations")
        if len(a.weather) != len(b.weather):
            raise RuntimeError("REACT conditions differ in weather schedule")
        for wa, wb in zip(a.weather, b.weather, strict=True):
            for field in (
                "wind_speed_ms",
                "wind_dir_from_deg",
                "dead_fm_1h_pct",
                "dead_fm_10h_pct",
                "dead_fm_100h_pct",
                "live_herb_fm_pct",
                "live_woody_fm_pct",
                "temperature_c",
            ):
                va, vb = getattr(wa, field), getattr(wb, field)
                if va is None or vb is None:
                    if va is not vb:
                        raise RuntimeError("REACT conditions differ in weather availability")
                elif not np.array_equal(va, vb):
                    raise RuntimeError(f"REACT conditions differ in weather field {field}")


def train_condition(
    label: str,
    cases: list[Case],
    steps: int,
    seed: int,
    output: Path,
) -> tuple[MaskablePPO, dict[str, Any]]:
    monitor_path = output / f"training_{label}.monitor.csv"
    train_env = Monitor(
        ContainmentPlannerEnv(cases),
        filename=str(output / f"training_{label}"),
        info_keywords=("scenario",),
    )
    model = MaskablePPO(
        "MlpPolicy",
        train_env,
        learning_rate=3e-4,
        n_steps=64,
        batch_size=32,
        n_epochs=4,
        gamma=0.99,
        gae_lambda=0.95,
        clip_range=0.2,
        ent_coef=0.01,
        policy_kwargs={"net_arch": {"pi": [64, 64], "vf": [64, 64]}},
        seed=seed,
        device="cpu",
        verbose=0,
    )
    started = perf_counter()
    model.learn(total_timesteps=steps, progress_bar=False)
    elapsed = perf_counter() - started
    train_env.close()
    model_path = output / f"maskable_ppo_{label}"
    model.save(model_path)
    return model, {
        "condition": label,
        "timesteps_requested": steps,
        "timesteps_observed": model.num_timesteps,
        "seed": seed,
        "wall_seconds": elapsed,
        "steps_per_second": steps / max(elapsed, 1e-9),
        "model_file": str(model_path.with_suffix(".zip")),
        "model_sha256": hashlib.sha256(model_path.with_suffix(".zip").read_bytes()).hexdigest(),
        "monitor_file": str(monitor_path),
    }


def evaluate_episode(
    case: Case,
    *,
    fixed_action: int | None = None,
    model: MaskablePPO | None = None,
    random_seed: int | None = None,
) -> dict[str, Any]:
    env = ContainmentPlannerEnv([case])
    obs, _ = env.reset(seed=random_seed, options={"case_index": 0})
    rng = np.random.default_rng(random_seed)
    actions = []
    inference_seconds = []
    while True:
        mask = env.action_masks()
        if model is not None:
            started = perf_counter()
            action, _ = model.predict(
                obs,
                action_masks=get_action_masks(env),
                deterministic=True,
            )
            inference_seconds.append(perf_counter() - started)
            action_index = int(np.asarray(action).reshape(-1)[0])
        elif fixed_action is not None:
            action_index = fixed_action
        else:
            action_index = int(rng.choice(np.flatnonzero(mask)))
        actions.append(action_index)
        obs, _, terminated, truncated, info = env.step(action_index)
        if terminated or truncated:
            stats = info["episode_statistics"]
            sim = env.simulation
            if sim is None:
                raise RuntimeError("Simulation disappeared before episode completion")
            trace = sim.trace.copy()
            counts = Counter(event["event_type"] for event in trace)
            abort_reasons = Counter(
                event["reason"]
                for event in trace
                if event["event_type"] == "task_aborted"
            )
            return {
                **stats,
                "actions": actions,
                "trace_event_counts": dict(counts),
                "abort_reasons": dict(abort_reasons),
                "_event_trace": trace,
                "inference_ms_per_decision": (
                    1000 * float(np.mean(inference_seconds)) if inference_seconds else 0.0
                ),
            }


def evaluate_no_intervention(case: Case) -> dict[str, Any]:
    sim = case.start("aniso", "none")
    for step in range(case.settings.horizon):
        sim.step(ContainmentPlannerEnv._weather_at(step, case))
    return {**sim.metrics(), "_event_trace": sim.trace.copy()}


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    keys = (
        "burned_km2",
        "new_km2",
        "avoided_km2",
        "contained",
        "contain_min",
        "escape",
        "water_l",
        "retardant_l",
        "line_m",
        "travel_km",
        "utilisation",
        "violations",
        "planner_s",
        "total_s",
        "inference_ms_per_decision",
    )
    result: dict[str, Any] = {"scenario_count": len(rows)}
    for key in keys:
        values = [float(row[key]) for row in rows if row.get(key) is not None]
        result[f"mean_{key}"] = float(np.mean(values)) if values else None
    return result


def evaluation_record(
    condition: str, scenario: str, label: str, outcome: dict[str, Any]
) -> dict[str, Any]:
    values = dict(outcome)
    final_mode = values.pop("policy", None)
    return {
        "condition": condition,
        "scenario": scenario,
        "policy": label,
        "simulator_policy_at_end": final_mode,
        **values,
    }


def plot_learning_curves(files: dict[str, Path], output: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(8, 4.5))
    for label, path in files.items():
        with path.open(newline="", encoding="utf-8") as handle:
            handle.readline()
            episodes = list(csv.DictReader(handle))
        rewards = np.array([float(row["r"]) for row in episodes])
        if rewards.size:
            window = min(20, rewards.size)
            curve = np.convolve(rewards, np.ones(window) / window, mode="valid")
            axis.plot(np.arange(window, rewards.size + 1), curve, label=label)
    axis.set(xlabel="Completed training episodes", ylabel="Mean episode reward (20-episode window)")
    axis.legend()
    axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(str(output), dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=4096)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output", type=Path, default=Path("reports/phase_8_2/pilot"))
    args = parser.parse_args()
    if args.steps < 64 or args.steps % 64:
        parser.error("--steps must be a positive multiple of 64")
    args.output.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(args.seed)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    settings = {
        "total_timesteps_per_condition": args.steps,
        "seed": args.seed,
        "device": "cpu",
        "policy": "MaskablePPO/MlpPolicy",
        "network": {"pi": [64, 64], "vf": [64, 64]},
        "n_steps": 64,
        "batch_size": 32,
        "n_epochs": 4,
        "learning_rate": 0.0003,
        "gamma": 0.99,
        "gae_lambda": 0.95,
        "clip_range": 0.2,
        "ent_coef": 0.01,
        "actions": ACTIONS,
        "reward": (
            "-new_cells/valid_cells - 2*new_simulated_fire_contacts "
            "- 0.01*invalid_action_fallback"
        ),
        "training_scenarios": TRAIN_NAMES,
        "validation_scenarios": VALIDATION_NAMES,
        "validation_reset_seeds": [args.seed + i + 1 for i in range(len(VALIDATION_NAMES))],
        "simulation_seed": 2026,
        "scenario_provenance": "predefined synthetic development fixtures only",
        "react_model": "frozen phase3_v1 logistic+guided_net; no retraining",
        "resource_configuration": "same existing five-type synthetic fleet per matched case",
        "forecast_refresh": "frozen issue-time probability maps; no post-intervention REACT refresh",
    }
    (args.output / "configuration.json").write_text(
        json.dumps(settings, indent=2), encoding="utf-8"
    )

    predictor = Predictor(MODEL_ROOT)
    training = {}
    validation = {}
    for label, model_predictor in (("no_react", None), ("with_react", predictor)):
        training[label] = build_cases(TRAIN_NAMES, model_predictor)
        validation[label] = build_cases(VALIDATION_NAMES, model_predictor)
    _assert_matched_cases(training["no_react"], training["with_react"])
    _assert_matched_cases(validation["no_react"], validation["with_react"])

    models = {}
    training_records = []
    monitor_files = {}
    for label in ("no_react", "with_react"):
        model, record = train_condition(
            label, training[label], args.steps, args.seed, args.output
        )
        models[label] = model
        training_records.append(record)
        monitor_files[label] = args.output / f"training_{label}.monitor.csv"

    result_rows = []
    trace_rows = []
    summaries = {}
    for label in ("no_react", "with_react"):
        rows_by_policy = {
            "no_intervention": [],
            "physics_only": [],
            "greedy": [],
            "rolling_milp": [],
            "nearest": [],
            "random_feasible": [],
            "rl_assisted": [],
        }
        for scenario_index, case in enumerate(validation[label]):
            seed = args.seed + scenario_index + 1
            baseline = evaluate_no_intervention(case)
            for event in baseline.pop("_event_trace"):
                trace_rows.append(
                    {
                        "condition": label,
                        "scenario": case.name,
                        "policy": "no_intervention",
                        **event,
                    }
                )
            rows_by_policy["no_intervention"].append(baseline)
            baseline["avoided_km2"] = 0.0
            result_rows.append(
                evaluation_record(label, case.name, "no_intervention", baseline)
            )
            for name, action_index in (
                ("physics_only", 0),
                ("greedy", 1),
                ("rolling_milp", 2),
                ("nearest", 3),
            ):
                outcome = evaluate_episode(case, fixed_action=action_index, random_seed=seed)
                outcome["avoided_km2"] = baseline["burned_km2"] - outcome["burned_km2"]
                for event in outcome.pop("_event_trace"):
                    trace_rows.append(
                        {
                            "condition": label,
                            "scenario": case.name,
                            "policy": name,
                            **event,
                        }
                    )
                rows_by_policy[name].append(outcome)
                result_rows.append(evaluation_record(label, case.name, name, outcome))
            random_outcome = evaluate_episode(
                case, random_seed=seed, fixed_action=None
            )
            random_outcome["avoided_km2"] = (
                baseline["burned_km2"] - random_outcome["burned_km2"]
            )
            for event in random_outcome.pop("_event_trace"):
                trace_rows.append(
                    {
                        "condition": label,
                        "scenario": case.name,
                        "policy": "random_feasible",
                        **event,
                    }
                )
            rows_by_policy["random_feasible"].append(random_outcome)
            result_rows.append(
                evaluation_record(label, case.name, "random_feasible", random_outcome)
            )
            learned = evaluate_episode(case, model=models[label], random_seed=seed)
            replay = evaluate_episode(case, model=models[label], random_seed=seed)
            if learned["actions"] != replay["actions"]:
                raise RuntimeError("Deterministic policy replay produced different actions")
            learned_trace = learned.pop("_event_trace")
            replay_trace = replay.pop("_event_trace")
            if learned_trace != replay_trace:
                raise RuntimeError("Deterministic event-trace replay produced different results")
            learned["avoided_km2"] = baseline["burned_km2"] - learned["burned_km2"]
            for event in learned_trace:
                trace_rows.append(
                    {
                        "condition": label,
                        "scenario": case.name,
                        "policy": "rl_assisted",
                        **event,
                    }
                )
            rows_by_policy["rl_assisted"].append(learned)
            result_rows.append(
                evaluation_record(label, case.name, "rl_assisted", learned)
            )
        summaries[label] = {
            policy: summarize_rows(rows)
            for policy, rows in rows_by_policy.items()
        }

    fields = sorted({key for row in result_rows for key in row})
    with (args.output / "matched_scenarios.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result_rows:
            writer.writerow(
                {
                    key: json.dumps(value, allow_nan=False)
                    if isinstance(value, (list, dict))
                    else value
                    for key, value in row.items()
                }
            )
    with (args.output / "event_traces.jsonl").open("w", encoding="utf-8") as handle:
        for event in trace_rows:
            handle.write(json.dumps(event, allow_nan=False) + "\n")

    plot_learning_curves(
        monitor_files, args.output / "learning_curves.png"
    )
    results = {
        "training": training_records,
        "evaluation": summaries,
        "evaluation_rows": len(result_rows),
        "event_trace_events": len(trace_rows),
        "validation_scenarios": VALIDATION_NAMES,
        "independent_evaluation_claim": False,
        "promotion_recommendation": "not eligible; synthetic one-seed pilot only",
    }
    (args.output / "results.json").write_text(
        json.dumps(results, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
