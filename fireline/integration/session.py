"""One session owns a treated episode and a matched reference. Storage belongs to the caller."""

from copy import deepcopy
from datetime import timedelta
from functools import wraps
from threading import RLock
from time import monotonic
from uuid import uuid4

import numpy as np

from fireline.contain.contract import resources, response
from fireline.contain.capabilities import legacy_state_to_lifecycle, EXTENDED_PROFILES
from fireline.contain.feasibility import assess_feasibility
from fireline.contain.predictive import (
    EXPERIMENTAL_POLICIES,
    PredictiveSimulation,
    make_predictive_config,
)
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import SPECS
from fireline.predictive.inputs import engines
from fireline.react.environment import WildfireSimEnv
from fireline.research.portfolio import allocate
from fireline.selection.offline import dispatch
from . import contracts as c
from .contracts import require, utc
from .scenario import plain, layer, feature, collection


def serial(fn):
    @c.boundary
    @wraps(fn)
    def call(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)

    return call


def stage(scene, request):
    """Nearest feasible cells to fixed staging points, or explicit caller-supplied bases."""
    cfg = (request.resources or c.Resources()).model_dump()
    bases = request.bases
    if bases is None:
        bases = {}
        r, col = np.indices((64, 64))
        for i, (kind, spec) in enumerate(SPECS.items()):
            count = cfg["max_" + kind + "s"]
            ok = np.isfinite(scene.terrain.cost(spec, scene.seed))
            cost = np.where(ok, (r - 36) ** 2 + (col - 28 - i) ** 2, np.inf)
            require(ok.sum() >= count, "No feasible staging positions.", "bases")
            bases[kind] = [
                list(map(int, divmod(int(index), 64)))
                for index in np.argsort(cost.ravel(), kind="stable")[:count]
            ]
    fleet, depot = resources(cfg, bases)
    return fleet, depot, cfg


class Episode:
    """Start both arms through the original Simulation and policy constructors."""

    def __init__(self, s, r, physics, engine, policy, pred, prevent):
        self.scene, self.request, self.physics = s, r, physics
        self.engine, self.policy, self.pred, self.prevent = engine, policy, pred, prevent
        if policy == "none":
            self.fleet, self.depot, self.cfg = [], {}, None
        else:
            self.fleet, self.depot, self.cfg = stage(s, r)

    def start(self, engine, policy):
        s, r = self.scene, self.request
        model = engines(self.physics)[c.ENGINE.index(self.engine)]
        env = WildfireSimEnv(
            s.sc, model, seed=r.seed, stochastic_sigma=r.stochastic_sigma, n_substeps=r.n_substeps
        )
        return Simulation(
            env,
            s.terrain,
            self.fleet,
            self.depot,
            policy,
            Settings(horizon=r.max_steps),
            self.pred,
            self.prevent,
            False,
        )

    def pair(self):
        p = self.policy
        if p in ("wide", "timed", "line", "portfolio", "constrained"):
            require(
                self.engine == "anisotropic_ca"
                and self.request.max_steps == 72
                and self.request.n_substeps == 1
                and self.request.stochastic_sigma == 0,
                "Research allocation requires deterministic anisotropic 72 ticks with one substep.",
                "policy",
            )
            sim = allocate(self, p)
        elif p in ("both", "rolling", "none", "sequence", "top64", "linked"):
            sim = dispatch(self, p)
        elif p in EXPERIMENTAL_POLICIES:
            base = self.start(self.engine, "rolling")
            sim = PredictiveSimulation(
                base.env,
                base.map,
                list(base.units.values()),
                base.depot,
                mode=p,
                cfg=base.cfg,
                pred=base.pred,
                prevent=base.prevent,
                record=False,
                pred_cfg=make_predictive_config(p),
            )
        else:
            sim = self.start(self.engine, p)
        return sim, self.start(self.engine, "none")


class Session:
    def __init__(self, episode, model_name):
        self._lock = RLock()
        self.id = "sim-" + uuid4().hex
        self._s = episode.scene
        self._model_name = model_name
        self._checkpoints = {}
        self._created = utc()
        self._started = monotonic()
        self._seq = 0
        self._reset(episode)

    def _reset(self, ep):
        self._sim, self._ref = ep.pair()
        self._ep = ep
        self._status = "initialized"
        self._history = []
        self._checkpoints.clear()
        self._track()
        self._touch()

    def _touch(self):
        self._updated = utc()
        self._seq += 1

    def _stamp(self, i):
        return utc(self._s.issue + timedelta(minutes=int(i) * 10))

    def _counts(self):
        e = self._sim.env
        n = int(e.burned_or_burning_mask.sum())
        return dict(
            step_index=e.step_index,
            simulation_time_min=e.time_min,
            simulation_timestamp_utc=self._stamp(e.step_index),
            burned_cells=n,
            burning_cells=int((e.state == 1).sum()),
            active_front_cells=int(e.active_front_mask.sum()),
            burned_area_km2=n * 0.01,
        )

    def _track(self):
        e = self._sim.env
        if self._history and self._history[-1]["step_index"] == e.step_index:
            self._history.pop()
        delta = None
        if self._history:
            cells = [
                [
                    int(r),
                    int(k),
                    int(e.state[r, k]),
                    float(e.arrival_time_min[r, k]) if np.isfinite(e.arrival_time_min[r, k]) else None,
                ]
                for r, k in np.argwhere(self._prev != e.state)
            ]
            m = self._counts()
            m.pop("active_front_cells")
            delta = dict(
                **m,
                changed_cells=cells,
                active_front_cells_rc=np.argwhere(e.active_front_mask).tolist(),
                boundary_crossed=e.boundary_crossed,
            )
        self._history.append(
            dict(
                **self._counts(),
                delta=delta,
                interventions_at_step=sum(t["step_index"] == e.step_index for t in self._sim.events),
            )
        )

    def _allowed(self, *states):
        require(
            self._status in states,
            "Action unavailable in " + self._status,
            "status",
            "INVALID_TRANSITION",
            409,
        )

    @serial
    def transition(self, request):
        action = c.Transition.model_validate(request).action
        old = self._status
        if action == "reset":
            self._reset(self._ep)
        else:
            allowed, new = {
                "start": (("initialized",), "running"),
                "pause": (("running",), "paused"),
                "resume": (("paused",), "running"),
                "stop": (("initialized", "paused", "running"), "stopped"),
            }[action]
            self._allowed(*allowed)
            self._status = new
            self._touch()
        return dict(
            contract_version="1.0.0",
            session_id=self.id,
            action=action,
            previous_status=old,
            status=self._status,
            current_step=self._sim.now,
            simulation_time_min=self._sim.now * 10,
            message="Simulation " + self._status,
            updated_at_utc=self._updated,
        )

    @serial
    def step(self, request=None):
        count = c.Advance.model_validate({} if request is None else request).steps
        self._allowed("running")
        require(
            count + self._sim.now <= self._ep.request.max_steps, "Step exceeds session horizon.", "steps"
        )
        try:
            for _ in range(count):
                self._prev = self._sim.env.state.copy()
                self._sim.step(self._s.wx)
                self._ref.step(self._s.wx)
                self._track()
                self._touch()
            self._delta_seq = self._seq if count == 1 else -1
            if self._sim.now == self._ep.request.max_steps:
                self._status = "completed"
        except Exception as exc:
            self._status = "failed"
            self._touch()
            raise c.IntegrationError(
                500, "STEP_FAILED", "Restore a checkpoint or reset the session."
            ) from exc
        return self.state()

    @serial
    def state(self):
        self._allowed("initialized", "running", "paused", "completed", "stopped")
        e = self._sim.env
        i = e.interventions
        return dict(
            **self._counts(),
            state_grid=e.state.tolist(),
            arrival_time_min=layer(e.arrival_time_min),
            burned_mask=e.burned_or_burning_mask.tolist(),
            active_front_mask=e.active_front_mask.tolist(),
            firebreak_mask=i.firebreak_mask.tolist(),
            retardant_damping=i.retardant_damping.tolist(),
            water_moisture_bonus_pct=i.water_moisture_bonus_pct.tolist(),
            boundary_crossed=e.boundary_crossed,
            boundary_contact_steps=e.boundary_contact_steps,
        )

    @serial
    def history(self, include_deltas=True):
        points = deepcopy(self._history)
        if not include_deltas:
            for p in points:
                p["delta"] = None
        return dict(
            contract_version="1.0.0",
            session_id=self.id,
            scenario_id=self._s.id,
            data_origin="simulation_generated",
            time_step_minutes=10,
            total_steps=len(points),
            points=points,
        )

    @serial
    def frame(self, full=False):
        """Latest event only. A gap, branch, direct treatment or agent change needs a full snapshot."""
        d = self._history[-1]["delta"]
        if full or d is None or self._seq != getattr(self, "_delta_seq", -1):
            data = dict(update_mode="full", snapshot=self.state())
        else:
            data = dict(update_mode="delta", delta=deepcopy(d))
        return dict(
            event_id=f"{self.id}-{self._seq}",
            event_type="fire.state_updated",
            session_id=self.id,
            seq=self._seq,
            wall_clock_utc=self._updated,
            simulation_time_min=self._sim.now * 10,
            simulation_timestamp_utc=self._stamp(self._sim.now),
            playback_speed=self._ep.request.playback_speed,
            data_origin="simulation_generated",
            is_provisional=True,
            payload=data,
        )

    @serial
    def snapshot(self):
        r = self._ep.request
        return plain(
            dict(
                contract_version="1.0.0",
                session_id=self.id,
                scenario_id=self._s.id,
                data_origin="simulation_generated",
                model_id=self._ep.engine,
                mode=r.mode,
                status=self._status,
                weather_mode=r.weather_mode,
                created_at_utc=self._created,
                updated_at_utc=self._updated,
                wall_clock_elapsed_s=monotonic() - self._started,
                playback_speed=r.playback_speed,
                time_step_minutes=10,
                current_step=self._sim.now,
                max_steps=r.max_steps,
                simulation_time_min=self._sim.now * 10,
                simulation_timestamp_utc=self._stamp(self._sim.now),
                seed=r.seed,
                latest_seq=self._seq,
                spatial=self._s.spatial,
                state=self.state(),
                interventions_applied=self._events(),
                resources=self._ep.cfg,
                error=None,
            )
        )

    def _events(self):
        return [dict(t, timestamp_utc=self._stamp(t["step_index"])) for t in self._sim.events]

    @serial
    def contain(self, legacy_synthetic=False):
        self._allowed("initialized", "running", "paused", "completed", "stopped")
        require(
            type(legacy_synthetic) == bool and (not legacy_synthetic or self._s.synthetic),
            "The legacy origin applies only to synthetic fixtures.",
        )
        obj = response(self._sim, self._ref, self._s.id, legacy_synthetic=legacy_synthetic)
        obj.update(session_id=self.id, plan_id=f"{self.id}-{self._seq}")
        markers, routes, actions = [], [], []
        for unit in obj["agents"]:
            pt = self._s.xy(unit["row"], unit["col"])
            unit.update(lon=pt[0], lat=pt[1])
            path = [self._s.xy(*cell) for cell in unit["planned_route"]]
            unit["planned_route_wgs84"] = path
            props = dict(
                agent_id=unit["agent_id"], data_origin="simulation_generated", status=unit["status"]
            )
            markers.append(feature("Point", pt, **props))
            if path:
                routes.append(feature("LineString", [pt, *path], **props))
        for v in obj["interventions_planned"]:
            v["timestamp_utc"] = self._stamp(v["step_index"])
        for t in self._events():
            for row, col in zip(t["rows"], t["cols"]):
                actions.append(
                    feature(
                        "Point",
                        self._s.xy(row, col),
                        data_origin="simulation_generated",
                        action_type=t["action_type"],
                        agent_id=t["agent_id"],
                        step_index=t["step_index"],
                    )
                )
        obj.update(
            agents_geojson=collection(markers),
            routes_geojson=collection(routes),
            interventions_geojson=collection(actions),
        )
        return plain(obj)

    @serial
    def diagnostics(self):
        """Additive Phase 8.3 diagnostic payload keeping v1.1 contain schema untouched."""
        self._allowed("initialized", "running", "paused", "completed", "stopped")
        feas = assess_feasibility(self._sim)
        last = getattr(self._sim, "last_decision", None)
        agents = []
        for aid, a in self._sim.units.items():
            prof = EXTENDED_PROFILES.get(a.kind)
            ls_map = getattr(self._sim, "lifecycle", None)
            ls = ls_map[aid].value if ls_map and aid in ls_map else legacy_state_to_lifecycle(
                a.state, a.task.purpose if a.task else None, a.task.action if a.task else None
            ).value
            agents.append(
                dict(
                    agent_id=aid,
                    resource_category=prof.category if prof else "unknown",
                    resource_kind=a.kind,
                    lifecycle_state=ls,
                    current_assignment=None if a.task is None else dict(
                        task_id=a.task.id,
                        action=a.task.action,
                        target=list(a.task.target),
                        purpose=a.task.purpose,
                    ),
                    remaining_payload=a.stock,
                    payload_capacity=a.spec.capacity,
                    replenishment_status="refilling" if a.task and a.task.action == "refill" else (
                        "empty" if a.stock < a.spec.dose else "ready"
                    ),
                    provenance=prof.provenance if prof else "Phase 4 SPECS",
                )
            )
        predicted = None
        solver_status = "completed"
        fallback_reason = None
        eval_summary = []
        if last is not None:
            predicted = dict(
                selected_candidate=last.get("selected_candidate"),
                predicted_objective=last.get("predicted_objective"),
                predicted_window_new_burned_km2=last.get("predicted_new_burned_km2"),
                candidates_evaluated=last.get("candidates_evaluated"),
                candidates_generated=last.get("candidates_generated"),
                elapsed_ms=last.get("elapsed_ms"),
            )
            solver_status = last.get("solver_status", "completed")
            fallback_reason = last.get("fallback_reason")
            eval_summary = [
                {
                    k: v
                    for k, v in item.items()
                    if k != "scenarios"
                }
                for item in last.get("evaluated_candidates", [])
            ]
        return plain(
            dict(
                contract_extension="phase_8_3_diagnostics_v1",
                session_id=self.id,
                scenario_id=self._s.id,
                planner_mode=getattr(self._sim, "planner_mode", self._ep.policy),
                solver_status=solver_status,
                fallback_reason=fallback_reason,
                feasibility=feas.to_dict(),
                predicted_rollout_summary=predicted,
                candidate_evaluation_summary=eval_summary,
                observed_simulation_outcome=dict(
                    step_index=self._sim.now,
                    burned_km2=self._sim.metrics()["burned_km2"],
                    new_km2=self._sim.metrics()["new_km2"],
                    avoided_km2=self._ref.metrics()["burned_km2"] - self._sim.metrics()["burned_km2"],
                    contained=bool(self._sim.contained is not None),
                    violations=self._sim.violations,
                ),
                agents=agents,
                disclaimer="Offline research simulation diagnostics only; predicted rollout metrics are distinct from realized simulation outcomes.",
            )
        )

    @serial
    def compare(self):
        return plain(
            dict(
                session_id=self.id,
                scenario_id=self._s.id,
                release="phase52_v4",
                policy=self._ep.policy,
                physics=self._ep.engine,
                react_model=self._model_name,
                input_origin=self._s.data.data_origin,
                data_origin="simulation_generated",
                metrics=self.contain()["metrics"],
                treated=self._sim.metrics(),
                baseline=self._ref.metrics(),
                feasibility=assess_feasibility(self._sim).to_dict(),
                disclaimer="Matched simulated counterfactual only. Resource effects and staging are assumptions.",
            )
        )

    @serial
    def layers(self):
        obj = self.contain()
        return dict(
            agents=obj["agents_geojson"],
            routes=obj["routes_geojson"],
            interventions=obj["interventions_geojson"],
            treated=self._s.polygons(
                self._sim.env.burned_or_burning_mask, "treated", "simulation_generated", step=self._sim.now
            ),
            baseline=self._s.polygons(
                self._ref.env.burned_or_burning_mask, "baseline", "simulation_generated", step=self._ref.now
            ),
        )

    @serial
    def update_resources(self, request):
        self._allowed("initialized")
        require(self._ep.policy != "none", "No fleet in physics-only mode.")
        require(
            not self._sim.jobs and not self._checkpoints,
            "Reset before replacing committed resources.",
            None,
            "CONFLICT",
            409,
        )
        r = c.Update.model_validate(request)
        ep = self._ep
        cfg = ep.request.model_copy(update={"resources": r.resources, "bases": r.bases})
        self._reset(Episode(self._s, cfg, ep.physics, ep.engine, ep.policy, ep.pred, ep.prevent))
        return self.inventory()

    @serial
    def inventory(self):
        return plain(
            dict(
                config=self._ep.cfg,
                remaining_depot=self._sim.depot,
                task_ticks_left=self._sim.left,
                withdrawal_ticks_left=self._sim.escape_left,
                agents=self.contain()["agents"],
            )
        )

    @serial
    def outage(self, request):
        self._allowed("running", "paused")
        key = c.Outage.model_validate(request).agent_id
        require(key in self._sim.units, "Unknown unit.", "agent_id", "NOT_FOUND", 404)
        self._sim.unavailable(key)
        self._touch()
        return self.inventory()

    @serial
    def intervene(self, request):
        self._allowed("initialized", "running", "paused")
        a = c.Intervention.model_validate(request)
        kind = a.action_type
        require(kind != "burnout", "Burnout is unsupported.", "action_type", "UNSUPPORTED_CAPABILITY", 501)
        s = self._sim
        if self._ep.policy != "none":
            require(a.agent_id in s.units, "Unknown agent.", "agent_id", "NOT_FOUND", 404)
            unit = s.units[a.agent_id]
            require(
                len(a.rows) == 1 and a.strength in (None, unit.spec.strength),
                "Dispatch one target with the configured unit dose.",
            )
            require(s.contained is None, "Episode already contained.", None, "CONFLICT", 409)
            s.request(a.agent_id, kind, (a.rows[0], a.cols[0]), self._s.wx)
            n, strength, msg = 0, unit.spec.strength, "Queued for travel and work. No immediate treatment."
        else:
            require(
                kind in ("water", "retardant", "control_line") and a.agent_id is None,
                "Physics-only placement requires a treatment without an agent.",
            )
            strength = 1.0 if a.strength is None else a.strength
            require(kind == "water" or strength <= 1, "Line and retardant strength cannot exceed 1.")
            e = s.env
            cells = [
                (r, col)
                for r, col in zip(a.rows, a.cols)
                if e.state[r, col] == 0 or (kind != "control_line" and e.state[r, col] == 1)
            ]
            require(cells, "No eligible cells.")
            rows, cols = map(list, zip(*cells))
            n = e.apply_intervention(kind, rows, cols, strength)
            s.events.append(
                dict(
                    agent_id=None,
                    action_type=kind,
                    step_index=s.now,
                    rows=rows,
                    cols=cols,
                    strength=strength,
                    cells_modified=n,
                )
            )
            self._track()
            msg = "Applied simulated placement without inventory accounting."
        self._touch()
        return dict(
            contract_version="1.0.0",
            session_id=self.id,
            step_index=s.now,
            action_type=kind,
            cells_requested=len(a.rows),
            cells_modified=n,
            effective_strength=strength,
            data_origin="simulation_generated",
            message=msg,
        )

    @serial
    def checkpoint(self):
        self._allowed("initialized", "running", "paused", "completed", "stopped")
        require(
            len(self._checkpoints) < 8,
            "At most eight saved states per session. Release unused states.",
            None,
            "CHECKPOINT_LIMIT",
            409,
        )
        key = uuid4().hex
        self._checkpoints[key] = (
            self._sim.checkpoint(),
            self._ref.checkpoint(),
            self._status,
            deepcopy(self._history),
            deepcopy(getattr(self, "_prev", None)),
        )
        return dict(checkpoint_id=key, session_id=self.id, step_index=self._sim.now, status=self._status)

    @serial
    def restore(self, request):
        key = c.Restore.model_validate(request).checkpoint_id
        require(key in self._checkpoints, "Unknown checkpoint.", "checkpoint_id", "NOT_FOUND", 404)
        a, b, status, history, prev = self._checkpoints[key]
        sim, ref = self._ep.pair()
        sim.restore(a)
        ref.restore(b)
        self._sim, self._ref = sim, ref
        self._status, self._history, self._prev = status, deepcopy(history), deepcopy(prev)
        self._touch()
        return self.snapshot()

    @serial
    def discard(self, request):
        key = c.Restore.model_validate(request).checkpoint_id
        require(key in self._checkpoints, "Unknown checkpoint.", "checkpoint_id", "NOT_FOUND", 404)
        del self._checkpoints[key]
        return dict(checkpoint_id=key)
