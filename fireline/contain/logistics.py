"""Extended heterogeneous logistics simulation preserving legacy `Simulation` unchanged.

Adds:
- Explicit validated LifecycleState FSM with transition reasons.
- Finite facility inventories, compatibility rules (airtanker_base vs water_source vs staging),
  and FIFO parallel service queues (`WAITING`).
- Separate endurance budget (`E[i,t]`) and recovery cycles.
- Mobilization delay (`mobilization_ticks`) before first dispatch.
- Aerial simulated wind cutoffs.
- Distinct `water_tender` mobile logistics support agent with conserved water transfers.
- Exact per-step conservation verification across all facilities, agents, and in-transit tasks.
"""

from __future__ import annotations

from copy import deepcopy
from math import ceil
from time import perf_counter
from typing import Any

import numpy as np

from fireline.predictive import Prediction
from fireline.react.environment import WeatherState, WildfireSimEnv
from .capabilities import (
    EXTENDED_PROFILES,
    Facility,
    LifecycleState,
    ResourceProfile,
    TRANSFER,
    audit_conservation,
    legacy_state_to_lifecycle,
    validate_transition,
)
from .navigation import Terrain, move, routes
from .planning import Option, choose
from .simulation import Settings, Simulation, settled
from .units import Agent, Cell, LINE, RET, State, SUPPORT, Task, WATER, inside


def make_extended_agent(
    agent_id: str,
    kind: str,
    base: Cell,
    profile: ResourceProfile | None = None,
) -> Agent:
    """Create an Agent using a capability profile (preserves base legacy Spec values)."""
    prof = profile or EXTENDED_PROFILES[kind]
    if kind == "water_tender":
        # Water tender uses an explicit dummy kind fallback handled via profiles registry.
        raise ValueError("Use create_support_tender() for water_tender units")
    return Agent(agent_id, kind, base, prof.to_spec())


class SupportAgent(Agent):
    """Non-suppressing logistical support unit (e.g., mobile water_tender)."""

    def __init__(self, agent_id: str, kind: str, base: Cell, profile: ResourceProfile):
        if not agent_id or kind not in EXTENDED_PROFILES or not inside(base):
            raise ValueError("Invalid support agent")
        self.id = agent_id
        self.kind = kind
        self.base = base
        self.spec = profile.to_spec()
        self.state = State.IDLE
        self.pos = base
        self.stock = self.spec.capacity
        self.route = []
        self.task = None
        self.wait = 0
        self.distance_m = 0
        self.consumed = 0
        self.supplied = 0
        self.busy = 0
        self.credit = 0.0

    def assign(self, t: Task, path: list[Cell]):
        if self.state != State.IDLE or t.agent_id != self.id or t.action not in (*SUPPORT, TRANSFER):
            raise ValueError("Support unit unavailable or ineligible for action")
        self.task = t
        self.route = list(path)
        self.state = State.ASSIGNED
        self.credit = 0.0


class LogisticsSimulation(Simulation):
    """Backward-compatible subclass enforcing full Phase 8.3 logistics & conservation."""

    def __init__(
        self,
        env: WildfireSimEnv,
        terrain: Terrain,
        agents: list[Agent],
        facilities: dict[str, Facility],
        policy: str = "rolling",
        cfg: Settings = Settings(),
        pred: Prediction | None = None,
        prevent: np.ndarray | None = None,
        record: bool = True,
        profiles: dict[str, ResourceProfile] | None = None,
        enable_mobilization: bool = True,
        enable_endurance: bool = True,
        enable_wind_limits: bool = True,
        enable_queues: bool = True,
    ):
        self.profiles = dict(EXTENDED_PROFILES if profiles is None else profiles)
        self.facilities = deepcopy(facilities)
        self.enable_mobilization = bool(enable_mobilization)
        self.enable_endurance = bool(enable_endurance)
        self.enable_wind_limits = bool(enable_wind_limits)
        self.enable_queues = bool(enable_queues)
        # Aggregate initial depot strictly from facilities so Simulation.__init__ checks valid staging.
        agg_depot = {
            k: sum(f.stock[k] for f in self.facilities.values()) for k in (LINE, WATER, RET)
        }
        # Allow SupportAgent by initializing Simulation with direct-suppression agents first, then attaching.
        super().__init__(
            env,
            terrain,
            [a for a in agents if a.kind != "water_tender"],
            agg_depot,
            policy,
            cfg,
            pred,
            prevent,
            record=False,
        )
        # Re-add support agents if policy != "none".
        if policy != "none":
            for a in agents:
                if a.kind == "water_tender":
                    if a.id in self.units:
                        raise ValueError("Repeated ID")
                    cp = deepcopy(a)
                    if not np.isfinite(self.cost(cp)[cp.pos]):
                        raise ValueError("Invalid staging position for water_tender")
                    self.units[cp.id] = cp
                    self.escape_left[cp.id] = cfg.withdrawal_ticks
        # Recompute initial conservation totals across ALL agents + ALL facilities.
        self.initial = {
            k: sum(f.stock[k] for f in self.facilities.values())
            + sum(a.stock for a in self.units.values() if self.profiles[a.kind].material == k)
            for k in (LINE, WATER, RET)
        }
        self._sync_depot()
        self.lifecycle: dict[str, LifecycleState] = {}
        self.endurance: dict[str, int] = {}
        self.endurance_capacity: dict[str, int] = {}
        self.mobilization_left: dict[str, int] = {}
        self.recovery_left: dict[str, int] = {}
        self.task_facility: dict[str, str] = {}
        self.transfer_target_agent: dict[str, str] = {}
        self.lifecycle_counts: dict[str, int] = {s.value: 0 for s in LifecycleState}
        self.queue_wait_ticks: int = 0
        self.wind_hold_ticks: int = 0
        self.endurance_rest_ticks: int = 0
        self.mobilization_ticks_total: int = 0
        self.transfers_completed: int = 0
        self.water_transferred_l: int = 0
        self.current_wind_ms: float = 0.0
        for aid, a in self.units.items():
            prof = self.profiles[a.kind]
            init_ls = legacy_state_to_lifecycle(a.state)
            self.lifecycle[aid] = init_ls
            self.endurance_capacity[aid] = prof.endurance_capacity
            self.endurance[aid] = prof.endurance_capacity
            self.mobilization_left[aid] = prof.mobilization_ticks if self.enable_mobilization else 0
            self.recovery_left[aid] = 0
            if self.mobilization_left[aid] > 0 and init_ls == LifecycleState.AVAILABLE:
                self._transition(a, LifecycleState.WAITING, "mobilization_delay")
        self.record = record
        if record:
            self.history.append(self.snapshot())

    def _sync_depot(self) -> None:
        self.depot = {
            k: sum(f.stock[k] for f in self.facilities.values()) for k in (LINE, WATER, RET)
        }

    def _transition(self, agent: Agent, dst: LifecycleState, reason: str) -> None:
        src = self.lifecycle[agent.id]
        if src == dst:
            return
        validate_transition(src, dst, reason)
        self.lifecycle[agent.id] = dst
        self.log_event(
            "lifecycle_transition",
            agent,
            agent.task,
            reason=reason,
            from_state=src.value,
            to_state=dst.value,
        )

    def _compatible_facilities(self, agent: Agent, material: str) -> list[Facility]:
        prof = self.profiles[agent.kind]
        return [
            f
            for f in self.facilities.values()
            if f.can_serve(agent.kind, material) and f.kind in prof.compatible_facilities
        ]

    def _wind_restricted(self, agent: Agent) -> bool:
        if not self.enable_wind_limits:
            return False
        limit = self.profiles[agent.kind].wind_limit_ms
        return limit is not None and self.current_wind_ms > limit

    def _available_for_dispatch(self, agent: Agent) -> bool:
        if agent.state != State.IDLE:
            return False
        if self.lifecycle[agent.id] == LifecycleState.UNAVAILABLE:
            return False
        if self.mobilization_left[agent.id] > 0 or self.recovery_left[agent.id] > 0:
            return False
        if self.enable_endurance and self.endurance[agent.id] <= 0:
            return False
        return True

    def _refill_options(self, agent: Agent) -> list[Option]:
        prof = self.profiles[agent.kind]
        mat = prof.material
        if agent.stock >= agent.spec.capacity:
            return []
        facs = [f for f in self._compatible_facilities(agent, mat) if f.stock[mat] >= agent.spec.dose]
        if not facs:
            return []
        targets = {f.pos: f for f in facs}
        busy = {b.task.target for b in self.units.values() if b.task and b.task.action not in ("refill",)}
        valid_targets = {p for p in targets if p not in busy or p == agent.pos}
        if not valid_targets:
            return []
        paths = routes(agent, valid_targets, self.cost(agent), self.eta, self.now, self.cfg.margin)
        options: list[Option] = []
        for p, (path, ticks) in paths.items():
            fac = targets[p]
            work = max(prof.refill_ticks, prof.turnaround_ticks)
            queue_est = len(fac.wait_queue) * work if self.enable_queues else 0
            finish = self.now + ticks + work + queue_est
            limit = min(self.cfg.horizon, self.now + self.cfg.preview + 6, self.eta[p] - self.cfg.margin - 1)
            if finish > limit:
                continue
            qty = min(agent.spec.capacity - agent.stock, fac.stock[mat])
            if qty < agent.spec.dose:
                continue
            cost = ticks + work
            task = Task(
                "",
                p,
                "refill",
                4.0,
                int(limit),
                self.now,
                ticks,
                work,
                qty,
                agent.id,
                f"refill:{fac.id}",
            )
            utility = 4.0 / (1.0 + 0.16 * (cost + queue_est))
            options.append(Option(task, path, utility, cost))
        return options

    def _tender_options(self, tender: Agent) -> list[Option]:
        """Generate conserved mobile water transfer or forward reposition options for a water_tender."""
        if tender.stock < tender.spec.dose:
            return self._refill_options(tender)
        # Look for needy engines with low stock.
        needy = [
            u
            for u in self.units.values()
            if self.profiles[u.kind].can_receive_tender
            and u.state not in (State.OUT,)
            and u.stock < u.spec.capacity
            and (u.state == State.EMPTY or u.stock <= u.spec.dose)
            and self.eta[u.pos] > self.now + self.cfg.margin + 4
        ]
        options: list[Option] = []
        if needy:
            cost_grid = self.cost(tender)
            targets = {u.pos: u for u in needy if np.isfinite(cost_grid[u.pos])}
            if targets:
                paths = routes(tender, set(targets), cost_grid, self.eta, self.now, self.cfg.margin + 2)
                for p, (path, ticks) in paths.items():
                    eng = targets[p]
                    qty = min(tender.stock, eng.spec.capacity - eng.stock)
                    if qty < eng.spec.dose:
                        continue
                    work = self.profiles[tender.kind].service_ticks
                    finish = self.now + ticks + work
                    limit = min(self.cfg.horizon, self.now + self.cfg.preview + 6, self.eta[p] - self.cfg.margin - 2)
                    if finish > limit:
                        continue
                    task = Task(
                        "",
                        p,
                        TRANSFER,
                        3.5,
                        int(limit),
                        self.now,
                        ticks,
                        work,
                        qty,
                        tender.id,
                        f"transfer:{eng.id}",
                    )
                    options.append(Option(task, path, 3.5 / (1.0 + 0.16 * (ticks + work)), ticks + work))
        if not options:
            # Forward reposition closer to the centroid of active engines (never onto fire front!).
            engines = [u for u in self.units.values() if self.profiles[u.kind].can_receive_tender and u.state != State.OUT]
            if engines:
                er = int(np.mean([u.pos[0] for u in engines]))
                ec = int(np.mean([u.pos[1] for u in engines]))
                cost_grid = self.cost(tender)
                best_pos = None
                best_d = 10**9
                for dr in range(-4, 5):
                    for dc in range(-4, 5):
                        p = (er + dr, ec + dc)
                        if not inside(p) or p == tender.pos:
                            continue
                        if np.isfinite(cost_grid[p]) and self.eta[p] > self.now + 10:
                            d = abs(dr) + abs(dc)
                            if d < best_d:
                                best_d = d
                                best_pos = p
                if best_pos is not None:
                    paths = routes(tender, {best_pos}, cost_grid, self.eta, self.now, self.cfg.margin + 4)
                    if best_pos in paths:
                        path, ticks = paths[best_pos]
                        task = Task(
                            "",
                            best_pos,
                            "reposition",
                            0.5,
                            min(self.cfg.horizon, self.now + ticks + 4),
                            self.now,
                            ticks,
                            1,
                            0,
                            tender.id,
                            "tender_stage",
                        )
                        options.append(Option(task, path, 0.5 / (1.0 + 0.16 * (ticks + 1)), ticks + 1))
        return options

    def assignable(self, a: Agent, points: dict[Cell, float], action: str, manual: bool = False) -> list[Option]:
        if not self._available_for_dispatch(a):
            return []
        prof = self.profiles[a.kind]
        if action == "refill":
            return self._refill_options(a)
        if action == TRANSFER:
            if not prof.kind == "water_tender":
                return []
            return self._tender_options(a)
        if not prof.can_directly_suppress and action not in SUPPORT:
            return []
        if action not in SUPPORT and self._wind_restricted(a):
            return []
        return super().assignable(a, points, action, manual)

    def dispatch(self, o: Option) -> bool:
        t = o.task
        a = self.units[t.agent_id]
        if not self._available_for_dispatch(a):
            return False
        budget_pool = self.escape_left[t.agent_id] if t.purpose == "withdrawal" else self.left
        if budget_pool < o.cost or a.task is not None:
            return False
        # Exclusive target check except multi-agent compatible refills at shared facility bays.
        if t.action not in ("refill", TRANSFER):
            if any(b.task and b.task.target == t.target and b.task.action not in ("refill", TRANSFER) for b in self.units.values()):
                return False
        if t.action == "refill":
            fac_id = t.purpose.split(":", 1)[1] if t.purpose.startswith("refill:") else None
            if fac_id is None or fac_id not in self.facilities:
                # Fallback lookup by position and compatibility.
                mat = self.profiles[a.kind].material
                matches = [f for f in self._compatible_facilities(a, mat) if f.pos == t.target]
                if not matches:
                    return False
                fac = matches[0]
            else:
                fac = self.facilities[fac_id]
            mat = self.profiles[a.kind].material
            if not fac.can_serve(a.kind, mat):
                return False
            t.quantity = min(t.quantity, fac.stock[mat], a.spec.capacity - a.stock)
            if t.quantity < a.spec.dose:
                return False
            fac.stock[mat] -= t.quantity
            self._sync_depot()
            self.task_facility[a.id] = fac.id
        elif t.action == TRANSFER:
            eng_id = t.purpose.split(":", 1)[1] if t.purpose.startswith("transfer:") else None
            if eng_id is None or eng_id not in self.units:
                return False
            eng = self.units[eng_id]
            t.quantity = min(t.quantity, a.stock, eng.spec.capacity - eng.stock)
            if t.quantity < eng.spec.dose:
                return False
            a.stock -= t.quantity  # reserved in-flight on task.quantity
            self.transfer_target_agent[a.id] = eng_id
        self.serial += 1
        t.id = f"job-{self.serial:05d}"
        a.assign(t, o.path)
        self.jobs.append(t)
        target_ls = LifecycleState.WITHDRAWING if t.purpose == "withdrawal" else LifecycleState.DISPATCHED
        self._transition(a, target_ls, f"assigned:{t.action}")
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
            facility_id=self.task_facility.get(a.id),
        )
        if t.purpose == "withdrawal":
            self.escape_left[a.id] -= o.cost
        else:
            self.left -= o.cost
        return True

    def abort(self, a: Agent, reason: str) -> None:
        t = a.task
        if t is None:
            return
        if t.action == "refill":
            fac_id = self.task_facility.pop(a.id, None)
            if fac_id and fac_id in self.facilities:
                fac = self.facilities[fac_id]
                fac.stock[self.profiles[a.kind].material] += t.quantity
                fac.release_bay(a.id)
                self._sync_depot()
        elif t.action == TRANSFER:
            self.transfer_target_agent.pop(a.id, None)
            a.stock += t.quantity  # return reserved water to tender
        self.log_event("task_aborted", a, t, reason=reason)
        a.release(False)
        dst = LifecycleState.UNAVAILABLE if a.state == State.OUT else LifecycleState.AVAILABLE
        if self.lifecycle[a.id] != LifecycleState.UNAVAILABLE:
            self._transition(a, dst, f"abort:{reason}")

    def unavailable(self, agent_id: str, reason: str = "external_outage") -> None:
        a = self.units[agent_id]
        if a.task:
            self.abort(a, "resource_unavailable")
        for fac in self.facilities.values():
            fac.release_bay(agent_id)
        a.state = State.OUT
        self._transition(a, LifecycleState.UNAVAILABLE, reason)
        self.log_event("unit_unavailable", a, reason=reason, position=list(a.pos))

    def _tick_readiness(self, a: Agent) -> None:
        if a.state == State.OUT:
            return
        if self.mobilization_left[a.id] > 0:
            self.mobilization_left[a.id] -= 1
            self.mobilization_ticks_total += 1
            if self.mobilization_left[a.id] == 0 and a.state == State.IDLE and self.recovery_left[a.id] == 0:
                self._transition(a, LifecycleState.AVAILABLE, "mobilized")
            return
        if self.recovery_left[a.id] > 0:
            self.recovery_left[a.id] -= 1
            self.endurance_rest_ticks += 1
            if self.recovery_left[a.id] == 0:
                self.endurance[a.id] = self.endurance_capacity[a.id]
                if a.state == State.IDLE:
                    self._transition(a, LifecycleState.AVAILABLE, "endurance_recovered")
            return
        if self.enable_endurance and a.state == State.IDLE and self.endurance[a.id] <= 0:
            self.recovery_left[a.id] = self.profiles[a.kind].endurance_recovery_ticks
            self._transition(a, LifecycleState.WAITING, "endurance_recovery")

    def advance(self, a: Agent) -> bool:
        if a.state == State.OUT:
            return False
        self._tick_readiness(a)
        if self.mobilization_left[a.id] > 0 or self.recovery_left[a.id] > 0:
            return False
        if a.state == State.COOL:
            a.wait -= 1
            if not a.wait:
                a.state = State.IDLE
                self._transition(a, LifecycleState.AVAILABLE, "cooldown_complete")
            return False
        t = a.task
        if not t:
            return False
        a.busy += 1
        if self.now >= t.deadline:
            self.abort(a, "deadline_expired")
            return False
        if t.action not in (*SUPPORT, TRANSFER) and self.env.state[t.target] != 0:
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
                self.log_event("route_replanned", a, t, route_cells=len(path), additional_ticks=extra)
            origin = a.pos
            target_ls = (
                LifecycleState.WITHDRAWING
                if t.purpose == "withdrawal"
                else LifecycleState.RETURNING if t.action == "refill" else LifecycleState.TRAVELLING
            )
            self._transition(a, target_ls, "moving")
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
            if self.enable_endurance:
                self.endurance[a.id] = max(0, self.endurance[a.id] - 1)
            if not moved:
                self.abort(a, "movement_invalidated")
            return False
        if a.pos != t.target or not np.isfinite(self.cost(a)[a.pos]):
            self.abort(a, "invalid_work_location")
            return False
        # Finite parallel service bay queue check for refills!
        if t.action == "refill" and self.enable_queues:
            fac_id = self.task_facility.get(a.id)
            if fac_id and fac_id in self.facilities:
                fac = self.facilities[fac_id]
                if not fac.request_bay(a.id):
                    self.queue_wait_ticks += 1
                    self._transition(a, LifecycleState.WAITING, f"queue_wait:{fac.id}")
                    return False
        service_state = State.REFILL if t.action == "refill" else State.WORK
        service_ls = (
            LifecycleState.WITHDRAWING
            if t.purpose == "withdrawal"
            else LifecycleState.REPLENISHING if t.action == "refill" else LifecycleState.INTERVENING
        )
        if a.state != service_state or self.lifecycle[a.id] != service_ls:
            a.state = service_state
            self._transition(a, service_ls, f"service_start:{t.action}")
            self.log_event("service_started", a, t, position=list(a.pos), service_ticks=t.duration)
        t.progress += 1
        if self.enable_endurance and t.action != "refill":
            self.endurance[a.id] = max(0, self.endurance[a.id] - 1)
        return t.progress == t.duration

    def complete(self, a: Agent) -> None:
        t = a.task
        if t is None:
            return
        if t.action == "refill":
            fac_id = self.task_facility.pop(a.id, None)
            if fac_id and fac_id in self.facilities:
                fac = self.facilities[fac_id]
                fac.release_bay(a.id)
                fac.total_supplied_out[self.profiles[a.kind].material] += t.quantity
            a.stock += t.quantity
            a.supplied += t.quantity
        elif t.action == TRANSFER:
            eng_id = self.transfer_target_agent.pop(a.id, None)
            eng = self.units.get(eng_id) if eng_id else None
            if eng is None or eng.state == State.OUT or (abs(eng.pos[0] - a.pos[0]) + abs(eng.pos[1] - a.pos[1]) > 1):
                # Cannot complete transfer safely: abort() returns reserved stock to tender exactly once.
                self.abort(a, "transfer_recipient_unavailable")
                return
            room = eng.spec.capacity - eng.stock
            given = min(room, t.quantity)
            leftover = t.quantity - given
            eng.stock += given
            eng.supplied += given
            a.stock += leftover
            if eng.state == State.EMPTY and eng.stock >= eng.spec.dose:
                eng.state = State.IDLE
                self._transition(eng, LifecycleState.AVAILABLE, "resupplied_by_tender")
            self.transfers_completed += 1
            self.water_transferred_l += given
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
        if a.state == State.COOL:
            self._transition(a, LifecycleState.WAITING, "cooldown")
        else:
            self._transition(a, LifecycleState.AVAILABLE, "task_completed")

    def plan(self, wx: WeatherState) -> None:
        self.current_wind_ms = float(np.mean(wx.wind_speed_ms))
        wind = float(np.mean(wx.wind_dir_from_deg)), self.current_wind_ms
        if self.now % self.cfg.interval and wind == self.last_wind:
            self.withdraw()
            return
        self.last_wind = wind
        self.refresh(wx)
        self.withdraw()
        if not self.left:
            return
        ranking = self.fixed if self.policy == "static" else self.score
        order = np.argsort(-np.where(self.score > 0, ranking, 0).ravel(), kind="stable")[: self.cfg.top]
        points = {divmod(int(i), 64): ranking.flat[i] for i in order if ranking.flat[i] > 0}
        candidates: list[Option] = []
        for a in self.units.values():
            if not self._available_for_dispatch(a):
                continue
            prof = self.profiles[a.kind]
            if prof.kind == "water_tender":
                opts = self._tender_options(a)
                candidates.extend(opts)
                continue
            if self._wind_restricted(a):
                self.wind_hold_ticks += 1
                self._transition(a, LifecycleState.WAITING, "wind_limit_exceeded")
                continue
            if a.stock < a.spec.dose:
                opts = self._refill_options(a)
                if not opts:
                    # Stay EMPTY if no facility currently serves/has stock (a tender may arrive later!).
                    a.state = State.EMPTY
                    self._transition(a, LifecycleState.WAITING, "no_compatible_supply")
                    continue
            else:
                opts = self.assignable(a, points, prof.action)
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
            planner_mode=self.policy,
            candidate_count=len(points),
            feasible_option_count=len(candidates),
            selected_count=accepted,
            optimizer_fallback=bool(fail),
            budget_remaining=self.left,
        )

    def verify_conservation(self) -> dict[str, Any]:
        return audit_conservation(
            self.initial,
            self.facilities,
            list(self.units.values()),
            self.profiles,
        )

    def step(self, weather: WeatherState) -> None:
        if self.now >= self.cfg.horizon:
            raise StopIteration
        self.current_wind_ms = float(np.mean(weather.wind_speed_ms))
        start = perf_counter()
        if self.units and self.contained is None:
            self.plan(weather)
        done = [a for a in self.units.values() if self.advance(a)]
        self.planner_s += perf_counter() - start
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
        for aid, ls in self.lifecycle.items():
            self.lifecycle_counts[ls.value] = self.lifecycle_counts.get(ls.value, 0) + 1
        audit = self.verify_conservation()
        if not audit["ok"]:
            raise RuntimeError(f"Logistics conservation mismatch: {audit}")
        self.streak = self.streak + 1 if settled(self.env) else 0
        if self.streak >= self.cfg.confirm and self.contained is None:
            self.contained = self.now
            self.log_event("containment_confirmed", reason="strict_settled_condition", confirmation_ticks=self.cfg.confirm)
            for a in self.units.values():
                if a.task:
                    self.abort(a, "episode_contained")
        if self.record:
            self.history.append(self.snapshot())
        self.start_s += perf_counter() - start

    def metrics(self) -> dict[str, Any]:
        base = super().metrics()
        base.update(
            queue_wait_ticks=self.queue_wait_ticks,
            wind_hold_ticks=self.wind_hold_ticks,
            endurance_rest_ticks=self.endurance_rest_ticks,
            mobilization_ticks_total=self.mobilization_ticks_total,
            transfers_completed=self.transfers_completed,
            water_transferred_l=self.water_transferred_l,
            lifecycle_counts=dict(self.lifecycle_counts),
        )
        return base
