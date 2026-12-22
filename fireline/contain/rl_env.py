"""Optional Gymnasium wrapper for high-level CONTAIN planner selection."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Sequence

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from .scenarios import Case
from .simulation import Simulation
from .units import Agent, Spec, State, WATER, RET, LINE, SPECS
from .planning import signals


class ContainmentPlannerEnv(gym.Env):
    """Choose a constrained existing planner mode for each replanning interval."""

    ACTIONS = ("physics_only", "greedy", "rolling", "nearest")
    metadata = {"render_modes": []}

    def __init__(self, cases: Sequence[Case], engine: str = "aniso"):
        super().__init__()
        if not cases or engine not in ("aniso", "grouped"):
            raise ValueError("Expected development cases and a supported physics engine")
        if any(not case.weather or case.settings.horizon <= 0 for case in cases):
            raise ValueError("Cases require weather and a positive simulation horizon")
        self.cases = tuple(cases)
        self.engine = engine
        self.action_space = spaces.Discrete(len(self.ACTIONS))
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(50,), dtype=np.float32)
        self.simulation: Simulation | None = None
        self.case_index: int | None = None
        self.decisions = 0
        self.invalid_actions = 0
        self._recent_growth_cells = 0

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        options = options or {}
        requested_index = options.get("case_index")
        if requested_index is None:
            index = int(self.np_random.integers(len(self.cases)))
        elif type(requested_index) is int and 0 <= requested_index < len(self.cases):
            index = requested_index
        else:
            raise ValueError("case_index is outside the configured case manifest")
        self.case_index = index
        self.simulation = self.cases[index].start(self.engine, "rolling")
        self.decisions = 0
        self.invalid_actions = 0
        self._recent_growth_cells = 0
        return self._observation(), {
            "scenario": self.cases[index].name,
            "case_index": index,
            "seed": seed,
        }

    def action_masks(self) -> np.ndarray:
        sim = self._require_simulation()
        if not sim.units or all(a.state == State.OUT for a in sim.units.values()):
            return np.array([True, False, False, False], dtype=bool)
        return np.ones(len(self.ACTIONS), dtype=bool)

    def step(
        self, action: Any
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        sim = self._require_simulation()
        if sim.contained is not None or sim.now >= sim.cfg.horizon:
            raise RuntimeError("Episode is complete; call reset() before stepping again")

        mask = self.action_masks()
        valid = (
            isinstance(action, (int, np.integer))
            and not isinstance(action, (bool, np.bool_))
            and 0 <= int(action) < len(self.ACTIONS)
            and bool(mask[int(action)])
        )
        action_index = int(action) if valid else 0
        selected = self.ACTIONS[action_index]
        before_burned = int(sim.env.burned_or_burning_mask.sum())
        before_violations = sim.violations
        sim.policy = selected
        self.decisions += 1
        if not valid:
            self.invalid_actions += 1

        case_index = self.case_index
        if case_index is None:
            raise RuntimeError("Call reset() before using the environment")
        case = self.cases[case_index]
        end_step = min(sim.now + case.settings.interval, sim.cfg.horizon)
        while sim.now < end_step and sim.contained is None:
            sim.step(self._weather_at(sim.now, case))

        after_burned = int(sim.env.burned_or_burning_mask.sum())
        new_cells = max(0, after_burned - before_burned)
        valid_cells = max(1, int(sim.env.valid_mask.sum()))
        reward = -new_cells / valid_cells
        reward -= 2.0 * (sim.violations - before_violations)
        if not valid:
            reward -= 0.01
        self._recent_growth_cells = new_cells

        terminated = sim.contained is not None
        truncated = sim.now >= sim.cfg.horizon and not terminated
        info = {
            "scenario": case.name,
            "action": selected,
            "fallback": not valid,
            "invalid_actions": self.invalid_actions,
            "new_cells": new_cells,
            "burned_km2": sim.metrics()["burned_km2"],
            "contained": bool(terminated),
            "violations": sim.violations,
            "action_mask": self.action_masks().tolist(),
        }
        if terminated or truncated:
            info["episode_statistics"] = self.episode_statistics()
        return self._observation(), float(reward), terminated, truncated, info

    def checkpoint(self) -> dict[str, Any]:
        sim = self._require_simulation()
        return deepcopy(
            {
                "case_index": self.case_index,
                "simulation": sim.checkpoint(),
                "decisions": self.decisions,
                "invalid_actions": self.invalid_actions,
                "recent_growth_cells": self._recent_growth_cells,
                "rng_state": self.np_random.bit_generator.state,
            }
        )

    def restore(self, checkpoint: dict[str, Any]) -> np.ndarray:
        index = checkpoint.get("case_index")
        if type(index) is not int or not 0 <= index < len(self.cases):
            raise ValueError("Invalid checkpoint case index")
        if self.case_index != index or self.simulation is None:
            self.case_index = index
            self.simulation = self.cases[index].start(self.engine, "rolling")
        self.simulation.restore(checkpoint["simulation"])
        self.decisions = checkpoint["decisions"]
        self.invalid_actions = checkpoint["invalid_actions"]
        self._recent_growth_cells = checkpoint["recent_growth_cells"]
        self.np_random.bit_generator.state = deepcopy(checkpoint["rng_state"])
        return self._observation()

    def episode_statistics(self) -> dict[str, Any]:
        sim = self._require_simulation()
        case_index = self.case_index
        if case_index is None:
            raise RuntimeError("Call reset() before using the environment")
        return {
            "scenario": self.cases[case_index].name,
            "decisions": self.decisions,
            "invalid_actions": self.invalid_actions,
            **sim.metrics(),
        }

    def _observation(self) -> np.ndarray:
        sim = self._require_simulation()
        env = sim.env
        valid_cells = max(1, int(env.valid_mask.sum()))
        burned = env.burned_or_burning_mask
        agents = list(sim.units.values())
        case_index = self.case_index
        if case_index is None:
            raise RuntimeError("Call reset() before using the environment")
        count = max(1, len(agents))
        states = [a.state for a in agents]
        stock = np.mean(
            [
                a.stock / max(1, self._require_spec(a).capacity)
                for a in agents
            ]
        ) if agents else 0.0
        p, uncertainty, growth_probability, prevent = signals(
            sim.pred, sim.prevent, sim.now
        )
        case = self.cases[case_index]
        weather = self._weather_at(sim.now, case)
        wind_speed = self._mean(weather.wind_speed_ms, "wind speed")
        wind_direction = np.asarray(weather.wind_dir_from_deg, dtype=float)
        if wind_direction.size == 0 or not np.isfinite(wind_direction).all():
            raise ValueError("Wind direction observations must be finite")
        wind_radians = np.deg2rad(wind_direction)
        moisture = self._mean(weather.dead_fm_1h_pct, "one-hour fuel moisture")
        if weather.temperature_c is None:
            temperature = 0.5
            temperature_available = 0.0
        else:
            temperature = np.clip(
                (self._mean(weather.temperature_c, "temperature") + 60.0) / 125.0,
                0.0,
                1.0,
            )
            temperature_available = 1.0
        eta = sim.eta
        near_front = (
            np.isfinite(eta)
            & (eta > sim.now)
            & (eta <= sim.now + sim.cfg.preview)
            & (env.state == 0)
        )
        remaining_task_ticks = []
        for agent in agents:
            task = agent.task
            if task is None:
                continue
            spec = self._require_spec(agent)
            remaining_task_ticks.append(
                np.ceil(len(agent.route) / spec.speed)
                + max(0, task.duration - task.progress)
            )
        type_availability = []
        type_payload = []
        type_locations = []
        for kind in SPECS:
            group = [a for a in agents if a.kind == kind]
            type_availability.append(
                sum(a.state not in (State.OUT, State.EMPTY) for a in group) / len(group)
                if group
                else 0.0
            )
            type_payload.append(
                float(
                    np.mean(
                        [
                            a.stock / max(1, self._require_spec(a).capacity)
                            for a in group
                        ]
                    )
                )
                if group
                else 0.0
            )
            type_locations.extend(
                [
                    float(np.mean([a.pos[0] for a in group]) / 63.0),
                    float(np.mean([a.pos[1] for a in group]) / 63.0),
                ]
                if group
                else [0.0, 0.0]
            )
        values = np.array(
            [
                sim.now / max(1, sim.cfg.horizon),
                burned.sum() / valid_cells,
                np.count_nonzero(env.state == 1) / valid_cells,
                np.count_nonzero(env.active_front_mask) / valid_cells,
                min(1.0, self._recent_growth_cells / valid_cells),
                float(env.boundary_crossed),
                sum(state == State.IDLE for state in states) / count,
                sum(state in (State.TRAVEL, State.RETURN) for state in states) / count,
                sum(state == State.WORK for state in states) / count,
                sum(state == State.REFILL for state in states) / count,
                sum(state in (State.OUT, State.EMPTY) for state in states) / count,
                float(stock),
                sim.depot[WATER] / max(1, sim.initial[WATER]),
                sim.depot[RET] / max(1, sim.initial[RET]),
                sim.depot[LINE] / max(1, sim.initial[LINE]),
                sim.left / max(1, sim.cfg.budget),
                np.count_nonzero(near_front) / valid_cells,
                growth_probability,
                float(p.mean()),
                float(uncertainty.mean()),
                float(prevent.mean()),
                min(
                    1.0,
                    sum(a.distance_m for a in agents)
                    / max(1, sim.cfg.horizon * 20 * 100 * count),
                ),
                np.count_nonzero(sim.score > 0) / valid_cells,
                min(1.0, float(np.mean(remaining_task_ticks)) / sim.cfg.horizon)
                if remaining_task_ticks
                else 0.0,
                min(1.0, wind_speed / 80.0),
                (float(np.sin(wind_radians).mean()) + 1.0) / 2.0,
                (float(np.cos(wind_radians).mean()) + 1.0) / 2.0,
                np.clip(moisture / 100.0, 0.0, 1.0),
                temperature,
                temperature_available,
                *type_availability,
                *type_payload,
                *type_locations,
            ],
            dtype=np.float32,
        )
        return np.clip(values, 0.0, 1.0)

    @staticmethod
    def _mean(values: np.ndarray, name: str) -> float:
        array = np.asarray(values, dtype=float)
        if array.size == 0 or not np.isfinite(array).all():
            raise ValueError(f"{name} observations must be finite and non-empty")
        return float(array.mean())

    @staticmethod
    def _require_spec(agent: Agent) -> Spec:
        if agent.spec is None:
            raise RuntimeError(f"Agent {agent.id!r} has no resource specification")
        return agent.spec

    @staticmethod
    def _weather_at(step: int, case: Case):
        return case.weather[min(1, int(step >= case.settings.horizon // 2))]

    def _require_simulation(self) -> Simulation:
        if self.simulation is None or self.case_index is None:
            raise RuntimeError("Call reset() before using the environment")
        return self.simulation
