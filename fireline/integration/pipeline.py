"""Verified, offline CPU boundary. Create once per worker and register trusted inputs."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from time import perf_counter
from typing import get_args
import hashlib, json, zipfile
import numpy as np
import pandas as pd

from fireline.predictive.prevent import environmental_vulnerability, FireDayProxy
from fireline.predictive.inputs import simulate
from fireline.selection.offline import load_model, verify, react_v1
from fireline.selection.forecast import MODES, LATER
from fireline.selection.forcing import Sequence, forecast as forced
from fireline.selection.occurrence import local_recorded_start
from fireline.refinement.ignition import recorded_start
from fireline.research.calendar import record
from fireline.research.spread import Spread
from . import contracts as c
from .contracts import require, boundary, instant, utc
from .scenario import Scene, array, layer, weather, plain


def ranks(s, req):
    s.match(req.timestamp_utc)
    fields = {}
    for k in ("wind_speed_ms", "dead_fm_1h_pct", "temperature_c", "precipitation_24h_mm"):
        override = getattr(req, "override_" + k)
        v = getattr(s.w, k)
        require(override is not None or v is not None, "Missing susceptibility input.", k)
        fields[k] = array(v) if override is None else np.full((64, 64), override)
    return environmental_vulnerability(
        fuel_model_40=s.sc.fuel_code_40,
        slope_deg=s.sc.slope_deg,
        valid_mask=s.sc.operational_valid_mask,
        **fields,
    )


def version(name):
    if name == c.STABLE:
        return "phase3_v1"
    if name == "phase5_v2":
        return name
    if name in (*MODES, *LATER):
        return "phase51_v3"
    return "phase52_v4"


class Pipeline:
    @boundary
    def __init__(self, archive="releases/phase52_v4.zip", settings=None):
        self.settings = c.Settings.model_validate({} if settings is None else settings)
        self._tmp = TemporaryDirectory(prefix="fireline-")
        self._root = Path(self._tmp.name)
        self._lock = RLock()
        self._models = {}
        self._scenes = {}
        self._closed = False
        try:
            data = Path(archive).read_bytes()
            if hashlib.sha256(data).hexdigest() != c.SHA:
                raise ValueError("Archive digest")
            with zipfile.ZipFile(BytesIO(data)) as z:
                meta = json.loads(z.read("model_selection.json"))
                if meta["locked_test_authorized"] is not False or set(z.namelist()) != set(
                    meta["files"]
                ) | {"model_selection.json"}:
                    raise ValueError("Manifest")
                z.extractall(self._root)
            verify(self._root, meta)
            self._physics = meta["physics"]
            self._model(c.STABLE)
            self._model(self.settings.react)
        except Exception as exc:
            self.close()
            raise c.IntegrationError(
                503, "MODEL_UNAVAILABLE", "Missing, corrupt or incompatible phase52_v4 archive or runtime."
            ) from exc

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with self._lock:
            self._closed = True
            self._models.clear()
            self._scenes.clear()
            self._tmp.cleanup()

    def _check(self):
        require(not self._closed, "Pipeline is closed.", None, "MODEL_UNAVAILABLE", 503)

    def _model(self, name):
        with self._lock:
            self._check()
            if name not in self._models:
                v = version(name)
                if v == "phase52_v4":
                    model = Spread(self._root / v, *name.split("_"))
                else:
                    model = load_model(v, self._root, name if v == "phase51_v3" else None)
                self._models[name] = model
            return self._models[name]

    def health(self):
        return dict(
            status="closed" if self._closed else "ok",
            service="fireline",
            is_mock=False,
            contract_version=c.VERSION,
            timestamp_utc=utc(),
            models_loaded=not self._closed,
            warnings=[],
        )

    def capabilities(self):
        self._check()
        ids = [
            ("within_grid_rank_v1", "prevent", "phase3_v1"),
            ("ignition_probability", "prevent", "unavailable"),
            *[(k, "react", version(k)) for k in get_args(c.ModelID)],
            *[(k, "physics", "phase2_1") for k in c.ENGINE],
            ("both", "contain", "phase51_v3"),
        ]
        return dict(
            contract_version=c.VERSION,
            api_prefix="/api/v1",
            is_mock=False,
            grid_height=64,
            grid_width=64,
            resolution_m=100,
            time_step_minutes=10,
            simulation_area_km2=40.96,
            canonical_crs="EPSG:5070",
            supported_forecast_horizons_h=[12, 24, 36, 48],
            supported_interventions=dict(control_line=True, water=True, retardant=True, burnout=False),
            models=[
                dict(
                    model_id=k,
                    module=m,
                    version=v,
                    availability="unavailable" if v == "unavailable" else "available",
                    description=k.replace("_", " "),
                    supported_horizons_h=(
                        ([12, 24, 36] if k in LATER else [12, 24, 36, 48]) if m == "react" else None
                    ),
                    limitations=["Development evidence only."],
                    is_provisional=m == "contain",
                )
                for k, m, v in ids
            ],
            locked_holdout_note="2024 locked",
            release="phase52_v4",
            sha256=c.SHA,
            configuration=self.settings.model_dump(),
            policies=list(get_args(c.Policy)),
            device="cpu",
        )

    @boundary
    def register(self, environment):
        scene = Scene(environment)
        with self._lock:
            self._check()
            require(scene.id not in self._scenes, "Already registered.", "scenario_id", "DUPLICATE_ID", 409)
            self._scenes[scene.id] = scene
        return self.summary(scene.id)

    def _scene(self, name):
        c.guard(name)
        with self._lock:
            self._check()
            require(name in self._scenes, "Unknown scenario.", "scenario_id", "NOT_FOUND", 404)
            return self._scenes[name]

    def summary(self, scenario_id):
        s = self._scene(scenario_id)
        return dict(
            scenario_id=s.id,
            incident_id=s.data.incident_id,
            data_origin=s.data.data_origin,
            forecast_issue_time_utc=utc(s.issue),
            has_fire=bool(s.seed.any()),
            spatial=plain(s.spatial),
        )

    def scenarios(self):
        with self._lock:
            self._check()
            return [self.summary(k) for k in self._scenes]

    def environment(self, scenario_id):
        return plain(self._scene(scenario_id).export())

    @boundary
    def prevent(self, request):
        req = c.Prevent.model_validate(request)
        s = self._scene(req.scenario_id)
        v = ranks(s, req)
        q = v.relative_percentile
        bands = np.where(v.valid, np.digitize(q, [20, 40, 60, 80]) + 1, 0)
        names = ["invalid", "low", "moderate", "high", "very_high", "extreme"]
        limits = ["Within-grid ranks only.", "Input origin " + s.data.data_origin]
        limits.extend(
            "Scenario override " + k
            for k, x in req.model_dump().items()
            if k.startswith("override") and x is not None
        )
        return plain(
            dict(
                contract_version="1.0.0",
                scenario_id=s.id,
                data_origin="model_generated",
                model=v.model,
                model_availability="available",
                timestamp_utc=utc(s.issue),
                spatial=s.spatial,
                relative_percentile=layer(q),
                valid_mask=v.valid.tolist(),
                sensitivity_points=layer(v.sensitivity_points),
                factor_percentiles=(
                    {k: layer(a) for k, a in v.factor_percentiles.items()} if req.include_factors else None
                ),
                risk_class=bands.tolist(),
                risk_class_method="within_grid_percentile_bands_v1",
                risk_class_counts=dict(zip(names, np.bincount(bands.ravel(), minlength=6).tolist())),
                valid_cell_count=int(v.valid.sum()),
                mean_relative_percentile=float(np.nanmean(q)),
                max_relative_percentile=float(np.nanmax(q)),
                mean_sensitivity_points=float(np.nanmean(v.sensitivity_points)),
                ignition_probability=None,
                ignition_probability_availability="unavailable",
                ignition_probability_blocker="No validated cell ignition target.",
                limitations=limits,
            )
        )

    def ignition_probability(self):
        raise c.IntegrationError(501, "UNAVAILABLE", "Absolute cell ignition probability is unavailable.")

    @boundary
    def proxy(self, request):
        r = c.Proxy.model_validate(request)
        with self._lock:
            self._check()
            model = FireDayProxy(self._root / "phase3_v1", r.model)
            x = pd.DataFrame([r.model_dump()])
            q = model.score(x, calibrated=r.calibrated)
        return dict(
            model=r.model,
            model_version="phase3_v1",
            data_origin="model_generated",
            score=float(q[0]),
            calibrated=r.calibrated,
            is_ignition_probability=False,
            ignition_probability=None,
            limitations=["UCI next-day label only. Calibrated XGBoost reverses ranking."],
        )

    @boundary
    def recorded_start(self, request):
        r = c.Recorded.model_validate(request)
        for day in [r.day, *[v.date for v in r.weather]]:
            c.guard(day)
        w = pd.DataFrame([v.model_dump() for v in r.weather])
        w.index = pd.to_datetime(w.pop("date"), format="%Y-%m-%d")
        with self._lock:
            self._check()
            fn = {"site_weather": record, "adapted": local_recorded_start, "original": recorded_start}[
                r.model
            ]
            root = self._root / "phase5_v2" if r.model == "original" else self._root
            obj = fn(r.site, r.day, w, root=root)
            obj.setdefault("model_id", "odf_original")
            return plain(obj)

    def _predict(self, s, r):
        s.match(r.issue_time_utc)
        require(s.seed.any(), "REACT requires observed initial fire.", "initial_fire_mask")
        name = r.model_id or self.settings.react
        hours = r.max_horizon_hours
        if name in LATER:
            require(hours <= 36, "Second issue supports up to 36 h.", "max_horizon_hours")
        model = self._model(name)
        args = (s.sc, s.wx, s.frp, hours)
        series = [s.wx]
        cuts = None
        if name != "history":
            require(r.previous is None and r.previous_at is None, "History requires the history head.")
        if r.hourly:
            a = r.hourly
            require(
                name in (c.STABLE, "phase5_v2") and all(w.temporal_origin == "forecast" for w in a.states),
                "Only explicitly forecast fields with compatible models are accepted.",
            )
            require(
                all(
                    w.valid_mask is None or np.array(w.valid_mask)[s.sc.operational_valid_mask].all()
                    for w in a.states
                ),
                "Incomplete hourly forecast.",
            )
            seq = Sequence(
                instant(a.initialized),
                instant(a.available),
                tuple(instant(w.timestamp_utc) for w in a.states),
                tuple(weather(w, s.rotation) for w in a.states),
                a.source,
            )
            series = seq.hourly(s.issue, hours)
            if name == c.STABLE:
                pred = forced(model, *args[:3], seq, s.issue, hours)
            else:
                pred = model.predict(
                    *args,
                    forecast=dict(zip(seq.valid, series, strict=True)),
                    issued=a.available,
                    as_of=s.issue,
                )
        elif name == "history":
            require(r.previous is not None and r.previous_at, "Earlier footprint and issue required.")
            pred = model.predict(
                *args, previous=np.asarray(r.previous), previous_at=instant(r.previous_at), as_of=s.issue
            )
        elif isinstance(model, Spread):
            require(
                model.name != "context" or s.extra is not None,
                "Context fields required. Select native explicitly if absent.",
                "context",
            )
            pred, cuts = model.run(*args, extra=s.extra)
        else:
            pred = model.predict(*args)
        return model, pred, cuts, series

    @boundary
    def forecast(self, request):
        r = c.Forecast.model_validate(request)
        s = self._scene(r.scenario_id)
        t = perf_counter()
        model, pred, cuts, series = self._predict(s, r)
        ms = (perf_counter() - t) * 1000
        n = int(s.seed.sum())
        template = dict(
            contract_version="1.0.0",
            scenario_id=s.id,
            issue_time_utc=utc(s.issue),
            spatial=s.spatial,
            initial_fire_mask=s.seed.tolist(),
            initial_burned_cells=n,
            initial_burned_area_km2=n * 0.01,
            physics_time_step_minutes=10,
            supported_horizons_h=list(pred.hours),
            horizons=[
                dict(
                    horizon_hours=h,
                    equivalent_sim_steps_10min=h * 6,
                    target_time_utc=utc(s.issue + timedelta(hours=h)),
                )
                for h in pred.hours
            ],
        )
        obj = react_v1(template, pred, model, ms)
        obj["notes"].append("Input origin " + s.data.data_origin)
        if s.frp is None:
            obj["notes"].append("FRP unavailable. Frozen predictor uses zero as missing input.")
        if cuts:
            obj["model_version"] = "phase52_v4"
            for h, (threshold, gate) in zip(obj["horizons"], cuts, strict=True):
                h.update(
                    spatial_probability_threshold=threshold,
                    growth_gate_threshold=gate,
                    growth_gate_open=h["growth_probability"] >= gate,
                )
        if r.include_geojson_perimeters:
            for h, mask in zip(obj["horizons"], pred.cumulative_mask, strict=True):
                h["perimeter_geojson"] = s.polygons(
                    mask,
                    "react_predicted_perimeter",
                    "model_generated",
                    horizon_h=h["horizon_hours"],
                    model_id=pred.model,
                )
        if r.include_physics_arrival:
            arr = simulate(s.sc, series, self._physics, r.max_horizon_hours)
            obj["physics_arrival_time_min"] = {k: layer(a) for k, a in zip(c.ENGINE, arr)}
        return plain(obj)

    @boundary
    def simulation(self, request):
        from .session import Episode, Session

        r = c.Create.model_validate(request)
        s = self._scene(r.scenario_id)
        require(s.seed.any(), "Simulation requires a fire footprint.", "initial_fire_mask")
        engine = r.model_id or self.settings.physics
        control = r.mode == "contain_simulation"
        policy = (r.policy or self.settings.contain) if control else "none"
        require(control or r.policy in (None, "none"), "Physics-only sessions cannot dispatch a fleet.")
        model = r.react_model or self.settings.react
        pred = prevent = None
        if policy != "none":
            if policy != "physics_only":
                prevent = ranks(s, c.Prevent(scenario_id=s.id)).relative_percentile
                pred = self._predict(s, c.Forecast(scenario_id=s.id, model_id=model, max_horizon_hours=12))[
                    1
                ]
        else:
            require(r.resources is None and r.bases is None, "No inventory on an unstaffed simulation.")
        ep = Episode(s, r, self._physics, engine, policy, pred, prevent)
        return Session(ep, model if pred is not None else None)

    @boundary
    def optimize(self, request):
        """Run a fresh bounded counterfactual. Use Session.contain for an existing one."""
        r = c.Optimize.model_validate(request)
        require(r.session_id is None, "Use the existing session's contain method.", "session_id")
        steps = round(6 * r.horizon_hours)
        require(
            steps > 0 and abs(steps - 6 * r.horizon_hours) < 1e-8,
            "Use whole ten-minute steps.",
            "horizon_hours",
        )
        req = c.Create(
            scenario_id=r.scenario_id,
            seed=r.seed,
            max_steps=steps,
            resources=r.resources,
            policy="rolling" if r.use_react_uncertainty else self.settings.contain,
        )
        session = self.simulation(req)
        session.transition({"action": "start"})
        session.step({"steps": steps})
        return session.contain()
