"""Closed-loop coordination around the unmodified Phase 2.1 transition."""

from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass, asdict
from math import ceil
from time import perf_counter
import numpy as np
from fireline.react.environment import WildfireSimEnv, WeatherState
from fireline.react.models import NEIGHBORS_16
from fireline.predictive import Prediction
from .navigation import Terrain, routes, move
from .planning import Option, choose, lookahead, threat, POLICIES
from .units import Agent, Task, Cell, State, LINE, WATER, RET, SUPPORT, inside


@dataclass(frozen=True)
class Settings:
    withdrawal_ticks: int = 24
    horizon: int = 72
    interval: int = 6
    preview: int = 18
    margin: int = 1
    top: int = 18
    budget: int = 220
    timeout: float = 0.3
    confirm: int = 3

    def __post_init__(self):
        if (
            min(self.horizon, self.interval, self.preview, self.top, self.confirm) <= 0
            or min(self.margin, self.budget, self.timeout, self.withdrawal_ticks) < 0
        ):
            raise ValueError("Invalid planner settings")


def settled(env: WildfireSimEnv) -> bool:
    """Conservative terminal test. Even spent sources can have in-flight outgoing edges."""
    if env.boundary_crossed or (env.state == 1).any():
        return False
    for k, r, c in zip(*np.where(env.cell_progress > 0)):
        dr, dc, *_ = NEIGHBORS_16[k]
        y, x = r + dr, c + dc
        if 0 <= y < 64 and 0 <= x < 64 and env.state[y, x] == 0:
            return False
    return True


class Simulation:
    def __init__(
        self,
        env: WildfireSimEnv,
        terrain: Terrain,
        agents: list[Agent],
        reserves: dict[str, int],
        policy: str = "greedy",
        cfg: Settings = Settings(),
        pred: Prediction | None = None,
        prevent: np.ndarray | None = None,
        record: bool = True,
    ):
        if (
            env.state.shape != (64, 64)
            or env.scenario.resolution_m != 100
            or env.scenario.time_step_min != 10
            or env.step_index
            or not env.burned_or_burning_mask.any()
            or policy not in POLICIES
        ):
            raise ValueError("Invalid episode")
        self.env = deepcopy(env)
        self.map = deepcopy(terrain)
        self.map.valid &= env.valid_mask
        self.cfg = cfg
        self.policy = policy
        self.pred = pred
        self.prevent = prevent
        self.units = {a.id: deepcopy(a) for a in agents}
        if len(self.units) != len(agents):
            raise ValueError("Repeated ID")
        if policy == "none":
            self.units = {}
        for a in self.units.values():
            if not np.isfinite(self.cost(a)[a.pos]):
                raise ValueError("Invalid staging position")
        self.depot = {k: reserves.get(k, 0) for k in (LINE, WATER, RET)}
        if any(type(x) != int or x < 0 for x in self.depot.values()):
            raise ValueError("Invalid reserve")
        self.initial = {
            k: self.depot[k] + sum(a.stock for a in self.units.values() if a.spec.action == k)
            for k in self.depot
        }
        self.escape_left = {k: cfg.withdrawal_ticks for k in self.units}
        self.left = cfg.budget
        self.initial_cells = int(env.burned_or_burning_mask.sum())
        self.jobs: list[Task] = []
        self.events = []
        self.trace = []
        self.history = []
        self.record = record
        self.eta = np.full((64, 64), np.inf)
        self.score = np.zeros((64, 64))
        self.fixed = None
        self.last_wind = None
        self.fallbacks = self.failures = self.violations = self.streak = self.reroutes = 0
        self.contained = None
        self.planner_s = 0.0
        self.start_s = 0.0
        self.serial = 0
        if record:
            self.history.append(self.snapshot())

    @property
    def now(self):
        return self.env.step_index

    def log_event(
        self,
        event_type: str,
        agent: Agent | None = None,
        task: Task | None = None,
        reason: str | None = None,
        **details,
    ):
        self.trace.append(
            {
                "step_index": self.now,
                "event_type": event_type,
                "agent_id": None if agent is None else agent.id,
                "resource_kind": None if agent is None else agent.kind,
                "task_id": None if task is None else task.id,
                "action_type": None if task is None else task.action,
                "target": None if task is None else list(task.target),
                "reason": reason,
                **details,
            }
        )

    def cost(self, a: Agent):
        return self.map.cost(a.spec, self.env.state == 1)

    def assignable(self, a: Agent, points: dict[Cell, float], action: str, manual=False) -> list[Option]:
        s = a.spec
        if a.state != State.IDLE or action not in (*SUPPORT, s.action):
            return []
        if action not in SUPPORT and a.stock < s.dose:
            return []
        if action == "refill" and (a.stock >= s.capacity or self.depot[s.action] < s.dose):
            return []
        busy = {b.task.target for b in self.units.values() if b.task}
        ready = {
            p
            for p in points
            if inside(p)
            and p not in busy
            and (action != "refill" or p == a.base)
            and (action in SUPPORT or (self.env.state[p] == 0 and self.score[p] > 0))
        }
        paths = routes(a, ready, self.cost(a), self.eta, self.now, self.cfg.margin)
        options = []
        for p, (path, ticks) in paths.items():
            work = s.refill if action == "refill" else 1 if action == "reposition" else s.work
            cooldown = 0 if action in SUPPORT else s.cooldown
            finish = self.now + ticks + work
            limit = min(
                self.cfg.horizon - int(action not in SUPPORT),
                self.now + self.cfg.preview + 6,
                self.eta[p] - self.cfg.margin - 1 - cooldown,
            )
            if finish > limit:
                continue
            priority = float(points[p])
            purpose = "asset" if self.map.assets[p] > 0 else "front"
            if action in SUPPORT:
                purpose = action
            if manual:
                purpose = "manual"
            quantity = (
                s.dose
                if action not in SUPPORT
                else min(s.capacity - a.stock, self.depot[s.action]) if action == "refill" else 0
            )
            cost = ticks + work + cooldown
            task = Task(
                "", p, action, priority, int(limit), self.now, ticks, work, quantity, a.id, purpose
            )
            utility = priority / (1 + 0.16 * cost)
            if self.policy == "nearest" and action not in SUPPORT:
                utility = 1 / (1 + cost)
            if self.policy == "static":
                utility = priority
            if self.policy == "rolling" and action not in SUPPORT:
                # Emphasise treatments whose effects overlap the projected front.
                lag = self.eta[p] - finish
                utility *= 1 + (1 / (1 + 0.15 * lag) if np.isfinite(lag) else 0)
            options.append(Option(task, path, utility, cost))
        return options

    def dispatch(self, o: Option) -> bool:
        t = o.task
        a = self.units[t.agent_id]
        if (
            (self.escape_left[t.agent_id] if t.purpose == "withdrawal" else self.left) < o.cost
            or a.task
            or any(b.task and b.task.target == t.target for b in self.units.values())
        ):
            return False
        if t.action == "refill":
            t.quantity = min(t.quantity, self.depot[a.spec.action])
            if t.quantity < a.spec.dose:
                return False
            self.depot[a.spec.action] -= t.quantity
        self.serial += 1
        t.id = f"job-{self.serial:05d}"
        a.assign(t, o.path)
        self.jobs.append(t)
        self.log_event(
            "task_dispatched",
            a,
            t,
            origin=list(a.pos),
            route_cells=len(o.path),
            route=[list(p) for p in o.path],
            estimated_travel_ticks=t.travel,
            service_ticks=t.duration,
            reserved_ticks=o.cost,
            quantity=t.quantity,
        )
        if t.purpose == "withdrawal":
            self.escape_left[a.id] -= o.cost
        else:
            self.left -= o.cost
        return True

    def request(self, agent_id: str, action: str, target: Cell, weather: WeatherState) -> Task:
        """Manual requests still reserve resources and require travel and service."""
        if not inside(target) or agent_id not in self.units:
            raise ValueError("Invalid target or ID")
        self.refresh(weather)
        options = self.assignable(self.units[agent_id], {target: 10.0}, action, True)
        if not options or not self.dispatch(options[0]):
            raise ValueError("Infeasible request")
        return options[0].task

    def refresh(self, wx):
        self.eta = lookahead(self.env, wx, min(self.cfg.preview, self.cfg.horizon - self.now))
        use = self.policy != "physics_only"
        self.score = threat(
            self.env,
            self.eta,
            self.map.assets,
            self.pred if use else None,
            self.prevent if use else None,
            self.policy == "rolling",
        )
        if self.fixed is None:
            self.fixed = self.score.copy()

    def withdraw(self):
        """Forecast-triggered relocation with a separate finite emergency allowance."""
        for a in self.units.values():
            if (
                a.state not in (State.EMPTY, State.IDLE)
                or self.eta[a.pos] > self.now + 8
                or self.escape_left[a.id] < 2
            ):
                continue
            old = a.state
            a.state = State.IDLE
            r, c = a.pos
            points = {
                (y, x): 1.0
                for y in range(max(0, r - 8), min(64, r + 9))
                for x in range(max(0, c - 8), min(64, c + 9))
                if np.isinf(self.eta[y, x]) and self.env.state[y, x] != 1
            }
            opts = self.assignable(a, points, "reposition")
            if opts:
                best = min(opts, key=lambda o: (o.cost, self.score[o.task.target], o.task.target))
                best.task.purpose = "withdrawal"
                if self.dispatch(best):
                    continue
            a.state = old

    def plan(self, wx: WeatherState):
        wind = float(np.mean(wx.wind_dir_from_deg)), float(np.mean(wx.wind_speed_ms))
        if self.now % self.cfg.interval and wind == self.last_wind:
            self.withdraw()
            return
        self.last_wind = wind
        self.refresh(wx)
        self.withdraw()
        if not self.left:
            self.log_event(
                "planning_cycle",
                reason="dispatch_budget_exhausted",
                policy=self.policy,
                candidate_count=0,
                feasible_option_count=0,
                selected_count=0,
                budget_remaining=self.left,
            )
            return
        ranking = self.fixed if self.policy == "static" else self.score
        order = np.argsort(-np.where(self.score > 0, ranking, 0).ravel(), kind="stable")[: self.cfg.top]
        points = {divmod(int(i), 64): ranking.flat[i] for i in order if ranking.flat[i] > 0}
        candidates = []
        for a in self.units.values():
            if a.state != State.IDLE:
                continue
            s = a.spec
            if a.stock < s.dose:
                if self.depot[s.action] < s.dose:
                    a.state = State.EMPTY
                    continue
                opts = self.assignable(a, {a.base: 4.0}, "refill")
            else:
                opts = self.assignable(a, points, s.action)
                if not opts and a.pos != a.base:
                    opts = self.assignable(a, {a.base: 0.1}, "reposition")
            if not opts:
                self.failures += 1
            candidates.extend(opts)
        chosen, fail = choose(candidates, self.policy, self.left, self.cfg.timeout)
        self.fallbacks += int(fail)
        accepted = 0
        for o in chosen:
            if self.dispatch(o):
                accepted += 1
            else:
                self.failures += 1
        self.log_event(
            "planning_cycle",
            reason="receding_horizon",
            policy=self.policy,
            candidate_count=len(points),
            feasible_option_count=len(candidates),
            selected_count=accepted,
            optimizer_fallback=bool(fail),
            budget_remaining=self.left,
        )

    def abort(self, a: Agent, reason: str):
        t = a.task
        if t is None:
            raise RuntimeError("Cannot abort a unit without an active task")
        if t.action == "refill":
            self.depot[a.spec.action] += t.quantity
        self.log_event("task_aborted", a, t, reason=reason)
        a.release(False)

    def unavailable(self, agent_id: str, reason: str = "external_outage"):
        a = self.units[agent_id]
        if a.task:
            self.abort(a, "resource_unavailable")
        a.state = State.OUT
        self.log_event("unit_unavailable", a, reason=reason, position=list(a.pos))

    def advance(self, a: Agent) -> bool:
        if a.state == State.COOL:
            a.wait -= 1
            if not a.wait:
                a.state = State.IDLE
            return False
        t = a.task
        if not t:
            return False
        a.busy += 1
        if self.now >= t.deadline:
            self.abort(a, "deadline_expired")
            return False
        if t.action not in SUPPORT and self.env.state[t.target] != 0:
            self.abort(a, "target_no_longer_unburned")
            return False
        if self.eta[t.target] <= self.now + 1 + self.cfg.margin:
            self.abort(a, "fire_arrival_margin")
            return False
        if a.route:
            cost = self.cost(a)
            if any(
                not np.isfinite(cost[p]) or self.eta[p] <= self.now + 1 + self.cfg.margin for p in a.route
            ):
                alternate = routes(a, {t.target}, cost, self.eta, self.now, self.cfg.margin).get(t.target)
                if not alternate or self.now + alternate[1] + t.duration > t.deadline:
                    self.abort(a, "no_safe_reroute")
                    return False
                path, ticks = alternate
                extra = max(0, self.now - t.assigned + ticks - t.travel)
                if extra > self.left or (extra and t.purpose == "withdrawal"):
                    self.abort(a, "reroute_exceeds_budget")
                    return False
                self.left -= extra
                t.travel += extra
                a.route = path
                a.credit = 0.0
                self.reroutes += 1
                self.log_event(
                    "route_replanned",
                    a,
                    t,
                    route_cells=len(path),
                    additional_ticks=extra,
                )
            origin = a.pos
            moved = move(a, cost, self.eta, self.now, self.cfg.margin)
            if a.pos != origin:
                self.log_event(
                    "unit_moved",
                    a,
                    t,
                    origin=list(origin),
                    destination=list(a.pos),
                    remaining_route_cells=len(a.route),
                )
            if not moved:
                self.abort(a, "movement_invalidated")
            return False
        if a.pos != t.target or not np.isfinite(self.cost(a)[a.pos]):
            self.abort(a, "invalid_work_location")
            return False
        service_state = State.REFILL if t.action == "refill" else State.WORK
        if a.state != service_state:
            a.state = service_state
            self.log_event(
                "service_started",
                a,
                t,
                position=list(a.pos),
                service_ticks=t.duration,
            )
        t.progress += 1
        return t.progress == t.duration

    def complete(self, a: Agent):
        t = a.task
        if t.action == "refill":
            a.stock += t.quantity
            a.supplied += t.quantity
        elif t.action != "reposition":
            if self.env.state[t.target] != 0 or a.stock < t.quantity:
                reason = (
                    "target_no_longer_unburned"
                    if self.env.state[t.target] != 0
                    else "insufficient_resource_at_completion"
                )
                self.abort(a, reason)
                return
            r, c = t.target
            if not self.env.apply_intervention(t.action, [r], [c], a.spec.strength):
                self.abort(a, "intervention_rejected")
                return
            a.stock -= t.quantity
            a.consumed += t.quantity
            self.events.append(
                dict(
                    agent_id=a.id,
                    step_index=self.now,
                    action_type=t.action,
                    rows=[r],
                    cols=[c],
                    cells_modified=1,
                    strength=a.spec.strength,
                    timestamp_utc=None,
                )
            )
        self.log_event(
            "task_completed",
            a,
            t,
            position=list(a.pos),
            quantity=t.quantity,
            stock_remaining=a.stock,
        )
        a.release(True)

    def step(self, weather: WeatherState):
        if self.now >= self.cfg.horizon:
            raise StopIteration
        start = perf_counter()
        if self.units and self.contained is None:
            self.plan(weather)
        done = [a for a in self.units.values() if self.advance(a)]
        self.planner_s += perf_counter() - start
        # Work performed in [t,t+10) cannot affect that same interval.
        old = self.env.burned_or_burning_mask
        self.env.step(weather)
        if (old & ~self.env.burned_or_burning_mask).any():
            raise RuntimeError("Burn reversal")
        for a in self.units.values():
            if a.state != State.OUT and self.env.state[a.pos] == 1:
                self.log_event(
                    "fire_contact",
                    a,
                    a.task,
                    reason="simulated_fire_reached_agent",
                    position=list(a.pos),
                )
                self.unavailable(a.id, reason="simulated_fire_contact")
                self.violations += 1
            elif a in done:
                self.complete(a)
        for k, initial in self.initial.items():
            balance = self.depot[k] + sum(
                a.stock + a.consumed + (a.task.quantity if a.task and a.task.action == "refill" else 0)
                for a in self.units.values()
                if a.spec.action == k
            )
            if balance != initial or any(
                not 0 <= a.stock <= a.spec.capacity for a in self.units.values()
            ):
                raise RuntimeError("Inventory mismatch")
        self.streak = self.streak + 1 if settled(self.env) else 0
        if self.streak >= self.cfg.confirm and self.contained is None:
            self.contained = self.now
            self.log_event(
                "containment_confirmed",
                reason="strict_settled_condition",
                confirmation_ticks=self.cfg.confirm,
            )
            for a in self.units.values():
                if a.task:
                    self.abort(a, "episode_contained")
        if self.record:
            self.history.append(self.snapshot())
        self.start_s += perf_counter() - start

    def snapshot(self) -> dict:
        return dict(
            step=self.now,
            agents=[asdict(a) for a in self.units.values()],
            fire_state=self.env.state.tolist(),
            remaining=self.depot.copy(),
            metrics=self.metrics(),
        )

    def playback(self, step: int) -> dict:
        return deepcopy(self.history[step])

    def checkpoint(self) -> dict:
        return deepcopy({**vars(self), "env": self.env.serialize()})

    def restore(self, state: dict):
        data = deepcopy(state)
        self.env.deserialize(data.pop("env"))
        vars(self).update(data)

    def metrics(self) -> dict:
        mask = self.env.burned_or_burning_mask
        burned = int(mask.sum())
        used = {k: sum(a.consumed for a in self.units.values() if a.spec.action == k) for k in self.depot}
        return dict(
            policy=self.policy,
            steps=self.now,
            burned_km2=burned * 0.01,
            new_km2=(burned - self.initial_cells) * 0.01,
            contained=int(self.contained is not None),
            contain_min=None if self.contained is None else self.contained * 10,
            escape=int(self.env.boundary_crossed),
            asset_km2=float(self.map.assets[mask].sum()) * 0.01,
            water_l=used[WATER],
            retardant_l=used[RET],
            line_m=used[LINE] * 100,
            travel_km=sum(a.distance_m for a in self.units.values()) / 1000,
            utilisation=sum(a.busy for a in self.units.values()) / max(1, len(self.units) * self.now),
            tasks=len(self.jobs),
            completion=sum(t.status == "completed" for t in self.jobs) / max(1, len(self.jobs)),
            refills=sum(t.action == "refill" and t.status == "completed" for t in self.jobs),
            refill_demand=sum(t.action == "refill" for t in self.jobs),
            aborts=sum(t.status == "aborted" for t in self.jobs),
            violations=self.violations,
            unreachable=self.failures,
            fallbacks=self.fallbacks,
            reroutes=self.reroutes,
            withdrawal_used=sum(self.cfg.withdrawal_ticks - x for x in self.escape_left.values()),
            budget_used=self.cfg.budget - self.left,
            planner_s=self.planner_s,
            total_s=self.start_s,
        )
