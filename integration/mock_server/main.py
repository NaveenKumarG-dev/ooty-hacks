"""FIRELINE Standalone Lightweight Mock API Server (v1.0.0).

Runs completely WITHOUT PyTorch, CUDA, trained model checkpoints, or raw datasets.
Serves the generated JSON fixtures under `integration/mocks/` over REST and WebSocket.

Start locally:
    uvicorn integration.mock_server.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

INTEGRATION_ROOT = Path(__file__).resolve().parent.parent
MOCKS_ROOT = INTEGRATION_ROOT / "mocks"
SCENARIOS_ROOT = MOCKS_ROOT / "scenarios"
MODEL_GEN_ROOT = MOCKS_ROOT / "model_generated"
WS_ROOT = MOCKS_ROOT / "websocket"

# Allow importing shared Pydantic v2 schemas directly without touching fireline/
if str(INTEGRATION_ROOT / "schemas" / "python") not in sys.path:
    sys.path.insert(0, str(INTEGRATION_ROOT / "schemas" / "python"))

import models as M  # noqa: E402

DEFAULT_PLAYBACK_SPEED = float(os.getenv("FIRELINE_MOCK_PLAYBACK_SPEED", "1.0"))
CORS_ORIGINS = [
    o.strip() for o in os.getenv("FIRELINE_MOCK_CORS_ORIGINS", "*").split(",") if o.strip()
]

app = FastAPI(
    title="FIRELINE Mock API Server",
    version=M.CONTRACT_VERSION,
    description=(
        "Standalone lightweight mock API serving FIRELINE v1.0.0 fixtures. "
        "Zero PyTorch, CUDA, model checkpoints, or raw datasets required. "
        "All synthetic responses are tagged with `X-Fireline-Mock: true` and `data_origin`."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Fireline-Mock", "X-Fireline-Contract-Version", "X-Request-ID"],
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_json(path: Path) -> Any:
    if not path.is_file():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def _error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    field: str | None = None,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    body = M.ApiErrorResponse(
        error=M.ApiErrorDetail(code=code, message=message, field=field, details=details or {}),
        request_id=f"req-{uuid.uuid4().hex[:10]}",
        timestamp_utc=_now_utc(),
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers={
            "X-Fireline-Mock": "true",
            "X-Fireline-Contract-Version": M.CONTRACT_VERSION,
        },
    )


@app.middleware("http")
async def add_mock_headers(request: Request, call_next: Any) -> Any:
    response = await call_next(request)
    response.headers["X-Fireline-Mock"] = "true"
    response.headers["X-Fireline-Contract-Version"] = M.CONTRACT_VERSION
    response.headers["X-Request-ID"] = f"req-{uuid.uuid4().hex[:10]}"
    return response


# ---------------------------------------------------------------------------
# In-memory session store seeded from scenario fixtures
# ---------------------------------------------------------------------------

CATALOG: dict[str, Any] = _load_json(SCENARIOS_ROOT / "catalog.json")
SCENARIO_IDS: set[str] = {s["scenario_id"] for s in CATALOG["scenarios"]}
SESSIONS: dict[str, dict[str, Any]] = {}
JOBS: dict[str, dict[str, Any]] = {}


def _seed_sessions() -> None:
    for sid in sorted(SCENARIO_IDS):
        sim_path = SCENARIOS_ROOT / sid / "simulation.json"
        if sim_path.is_file():
            sess = _load_json(sim_path)
            SESSIONS[sess["session_id"]] = sess
    # Seed one completed example job
    job_path = MOCKS_ROOT / "responses" / "job_status_response.json"
    if job_path.is_file():
        job = _load_json(job_path)
        JOBS[job["job_id"]] = job


_seed_sessions()


def _guard_holdout_and_exists(scenario_id: str) -> JSONResponse | None:
    if "2024" in scenario_id:
        return _error_response(
            403,
            "LOCKED_HOLDOUT_FORBIDDEN",
            "2024 chronological holdout incidents are strictly locked and cannot be served.",
            field="scenario_id",
            details={"year": 2024},
        )
    if scenario_id not in SCENARIO_IDS:
        return _error_response(
            404,
            "SCENARIO_NOT_FOUND",
            f"Scenario '{scenario_id}' not found. Call GET /api/v1/scenarios for available IDs.",
            field="scenario_id",
            details={"available": sorted(SCENARIO_IDS)},
        )
    return None


# ---------------------------------------------------------------------------
# System & Discovery
# ---------------------------------------------------------------------------


@app.get("/api/v1/health", tags=["System"], response_model=M.HealthResponse)
def get_health() -> dict[str, Any]:
    return M.HealthResponse(
        status="ok",
        service="fireline-mock-api",
        is_mock=True,
        timestamp_utc=_now_utc(),
        models_loaded=False,
        warnings=[
            "Running standalone mock server with static JSON fixtures (no PyTorch/CUDA/weights)."
        ],
    ).model_dump(mode="json")


@app.get("/api/v1/capabilities", tags=["System"], response_model=M.CapabilitiesResponse)
def get_capabilities() -> Any:
    return _load_json(MOCKS_ROOT / "responses" / "capabilities_response.json")


@app.get("/api/v1/jobs/{job_id}", tags=["System"], response_model=M.JobStatusResponse)
def get_job(job_id: str) -> Any:
    if job_id not in JOBS:
        return _error_response(404, "JOB_NOT_FOUND", f"Job '{job_id}' not found.", field="job_id")
    return JOBS[job_id]


# ---------------------------------------------------------------------------
# Scenarios & Environment
# ---------------------------------------------------------------------------


@app.get("/api/v1/scenarios", tags=["Scenarios & Environment"], response_model=M.ScenarioListResponse)
def list_scenarios(
    category: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    include_synthetic: bool = Query(default=True),
) -> dict[str, Any]:
    items = CATALOG["scenarios"]
    if category:
        items = [s for s in items if s.get("category") == category]
    if tag:
        items = [s for s in items if tag in s.get("tags", [])]
    if not include_synthetic:
        items = [s for s in items if not s.get("is_synthetic", True)]
    return {
        "contract_version": M.CONTRACT_VERSION,
        "is_mock": True,
        "count": len(items),
        "scenarios": items,
    }


@app.get("/api/v1/scenarios/{scenario_id}", tags=["Scenarios & Environment"], response_model=M.ScenarioSummary)
def get_scenario(scenario_id: str) -> Any:
    err = _guard_holdout_and_exists(scenario_id)
    if err:
        return err
    return next(s for s in CATALOG["scenarios"] if s["scenario_id"] == scenario_id)


@app.get(
    "/api/v1/scenarios/{scenario_id}/environment",
    tags=["Scenarios & Environment"],
    response_model=M.EnvironmentResponse,
)
def get_environment(scenario_id: str, include_weather_sequence: bool = Query(default=True)) -> Any:
    err = _guard_holdout_and_exists(scenario_id)
    if err:
        return err
    env = _load_json(SCENARIOS_ROOT / scenario_id / "environment.json")
    if not include_weather_sequence:
        env["weather_sequence"] = env["weather_sequence"][:1]
    return env


# ---------------------------------------------------------------------------
# PREVENT
# ---------------------------------------------------------------------------


@app.post("/api/v1/prevent/analyze", tags=["PREVENT"], response_model=M.PreventAnalysisResponse)
def analyze_prevent(req: M.PreventAnalysisRequest) -> Any:
    sid = req.scenario_id or "high_susceptibility"
    err = _guard_holdout_and_exists(sid)
    if err:
        return err
    data = _load_json(SCENARIOS_ROOT / sid / "prevent.json")
    if not req.include_factors:
        data["factor_percentiles"] = None
    data["ignition_probability"] = None  # Hard scientific invariant
    return data


@app.get("/api/v1/prevent/scenarios/{scenario_id}", tags=["PREVENT"], response_model=M.PreventAnalysisResponse)
def get_prevent(scenario_id: str, include_factors: bool = Query(default=True)) -> Any:
    # Also support real model_generated dev outputs
    mg_path = MODEL_GEN_ROOT / f"{scenario_id}_prevent_susceptibility.json"
    if mg_path.is_file():
        data = _load_json(mg_path)
        if not include_factors:
            data["factor_percentiles"] = None
        return data
    err = _guard_holdout_and_exists(scenario_id)
    if err:
        return err
    data = _load_json(SCENARIOS_ROOT / scenario_id / "prevent.json")
    if not include_factors:
        data["factor_percentiles"] = None
    data["ignition_probability"] = None
    return data


@app.post("/api/v1/prevent/ignition-probability", tags=["PREVENT"])
def request_ignition_probability() -> JSONResponse:
    return _error_response(
        501,
        "CAPABILITY_UNAVAILABLE",
        "Calibrated ignition probability is unavailable in phase3_v1 (Alberta registry returned HTTP 403). Use /api/v1/prevent/analyze for relative susceptibility.",
        field="ignition_probability",
        details={"fallback_model": "within_grid_rank_v1"},
    )


@app.post("/api/v1/prevent/proxy/fire-day", tags=["PREVENT"], response_model=M.PreventProxyResponse)
def score_fire_day_proxy(req: M.PreventProxyRequest) -> Any:
    # Lightweight deterministic mock score (zero ML deps)
    raw = 1.0 / (1.0 + pow(2.718281828, -(0.07 * req.temp_c - 0.03 * req.rh_pct + 0.02 * req.wind_kmh - 0.2 * req.rain_mm - 0.3)))
    return M.PreventProxyResponse(
        model=req.model,
        calibrated=req.calibrated,
        fire_day_score=round(float(max(0.0, min(1.0, raw))), 4),
    ).model_dump(mode="json")


# ---------------------------------------------------------------------------
# REACT
# ---------------------------------------------------------------------------


@app.post("/api/v1/react/forecast", tags=["REACT"], response_model=M.ReactForecastResponse)
def create_react_forecast(req: M.ReactForecastRequest) -> Any:
    if int(req.max_horizon_hours) not in (12, 24, 36, 48):
        return _error_response(
            422,
            "UNSUPPORTED_FORECAST_HORIZON",
            f"Unsupported horizon {req.max_horizon_hours}h. Allowed: [12, 24, 36, 48].",
            field="max_horizon_hours",
        )
    mg_path = MODEL_GEN_ROOT / f"{req.scenario_id}_react_forecast.json"
    if mg_path.is_file():
        data = _load_json(mg_path)
    else:
        err = _guard_holdout_and_exists(req.scenario_id)
        if err:
            return err
        data = _load_json(SCENARIOS_ROOT / req.scenario_id / "react.json")
    data["horizons"] = [h for h in data["horizons"] if h["horizon_hours"] <= int(req.max_horizon_hours)]
    data["supported_horizons_h"] = [h["horizon_hours"] for h in data["horizons"]]
    if not req.include_physics_arrival:
        data["physics_arrival_time_min"] = None
    if not req.include_geojson_perimeters:
        for h in data["horizons"]:
            h["perimeter_geojson"] = None
    return data


@app.get("/api/v1/react/forecasts/{scenario_id}", tags=["REACT"], response_model=M.ReactForecastResponse)
def get_react_forecast(
    scenario_id: str,
    max_horizon_hours: int = Query(default=48),
    source: str = Query(default="mock", pattern="^(mock|model_generated)$"),
) -> Any:
    if max_horizon_hours not in (12, 24, 36, 48):
        return _error_response(
            422,
            "UNSUPPORTED_FORECAST_HORIZON",
            f"Unsupported horizon {max_horizon_hours}h. Allowed: [12, 24, 36, 48].",
            field="max_horizon_hours",
        )
    if source == "model_generated":
        mg_path = MODEL_GEN_ROOT / f"{scenario_id}_react_forecast.json"
        if not mg_path.is_file():
            return _error_response(
                404,
                "MODEL_FIXTURE_NOT_FOUND",
                f"No model_generated fixture for '{scenario_id}'. Available: ['ar35846_2019', 'co38720_2023'].",
                field="scenario_id",
            )
        data = _load_json(mg_path)
    else:
        err = _guard_holdout_and_exists(scenario_id)
        if err:
            return err
        data = _load_json(SCENARIOS_ROOT / scenario_id / "react.json")
    data["horizons"] = [h for h in data["horizons"] if h["horizon_hours"] <= max_horizon_hours]
    data["supported_horizons_h"] = [h["horizon_hours"] for h in data["horizons"]]
    return data


# ---------------------------------------------------------------------------
# Simulations
# ---------------------------------------------------------------------------


@app.get("/api/v1/simulations", tags=["Simulation"])
def list_simulations() -> list[dict[str, Any]]:
    return list(SESSIONS.values())


@app.post("/api/v1/simulations", tags=["Simulation"], status_code=201, response_model=M.SimulationSession)
def create_simulation(req: M.SimulationCreateRequest) -> Any:
    err = _guard_holdout_and_exists(req.scenario_id)
    if err:
        return err
    base = _load_json(SCENARIOS_ROOT / req.scenario_id / "simulation.json")
    sess_id = f"sim-{req.scenario_id}-{uuid.uuid4().hex[:6]}"
    now = _now_utc()
    sess = dict(base)
    sess.update(
        {
            "session_id": sess_id,
            "model_id": req.model_id.value,
            "mode": req.mode.value,
            "status": M.SimulationStatus.INITIALIZED.value,
            "weather_mode": req.weather_mode.value,
            "created_at_utc": now,
            "updated_at_utc": now,
            "playback_speed": req.playback_speed,
            "max_steps": req.max_steps,
            "current_step": 0,
            "simulation_time_min": 0.0,
            "seed": req.seed,
            "resources": req.resources.model_dump(mode="json") if req.resources else sess.get("resources"),
        }
    )
    SESSIONS[sess_id] = sess
    return sess


@app.get("/api/v1/simulations/compare", tags=["CONTAIN (Provisional)"], response_model=M.SimulationComparisonResponse)
def compare_simulations(
    scenario_id: str = Query(...),
    baseline_session_id: str | None = Query(default=None),
    intervention_session_id: str | None = Query(default=None),
) -> Any:
    cpath = SCENARIOS_ROOT / scenario_id / "contain.json"
    if not cpath.is_file():
        return _error_response(
            404,
            "COMPARISON_NOT_AVAILABLE",
            f"No intervention comparison fixture for scenario '{scenario_id}'. Try 'firefighting_intervention', 'limited_resources', or 'resource_exhausted'.",
            field="scenario_id",
        )
    contain = _load_json(cpath)
    return M.SimulationComparisonResponse(
        scenario_id=scenario_id,
        baseline_session_id=baseline_session_id or f"sim-{scenario_id}-baseline",
        intervention_session_id=intervention_session_id or f"sim-{scenario_id}-001",
        data_origin=M.DataOrigin.PROVISIONAL_SYNTHETIC,
        is_provisional=True,
        metrics=M.ContainComparisonMetrics.model_validate(contain["metrics"]),
        notes=[
            "PROVISIONAL SYNTHETIC comparison generated from Phase 2.1 WildfireSimEnv paired rollouts.",
            "Phase 4 autonomous CONTAIN policies are not implemented.",
        ],
    ).model_dump(mode="json")


@app.get("/api/v1/simulations/{session_id}", tags=["Simulation"], response_model=M.SimulationSession)
def get_simulation(session_id: str) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    return SESSIONS[session_id]


def _transition(session_id: str, action: str, target: str, allowed_from: set[str] | None = None) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    sess = SESSIONS[session_id]
    prev = sess["status"]
    if allowed_from is not None and prev not in allowed_from:
        return _error_response(
            409,
            "INVALID_SIMULATION_STATE",
            f"Cannot '{action}' simulation while in state '{prev}'.",
            field="status",
            details={"current_status": prev, "allowed_from": sorted(allowed_from)},
        )
    sess["status"] = target
    if action == "reset":
        sess["current_step"] = 0
        sess["simulation_time_min"] = 0.0
    now = _now_utc()
    sess["updated_at_utc"] = now
    return M.SimActionResponse(
        session_id=session_id,
        action=action,  # type: ignore[arg-type]
        previous_status=M.SimulationStatus(prev),
        status=M.SimulationStatus(target),
        current_step=sess["current_step"],
        simulation_time_min=sess["simulation_time_min"],
        message=f"Mock simulation transitioned {prev} -> {target}.",
        updated_at_utc=now,
    ).model_dump(mode="json")


@app.post("/api/v1/simulations/{session_id}/start", tags=["Simulation"], response_model=M.SimActionResponse)
def start_simulation(session_id: str) -> Any:
    return _transition(session_id, "start", "running", {"created", "initialized", "paused"})


@app.post("/api/v1/simulations/{session_id}/pause", tags=["Simulation"], response_model=M.SimActionResponse)
def pause_simulation(session_id: str) -> Any:
    return _transition(session_id, "pause", "paused", {"running"})


@app.post("/api/v1/simulations/{session_id}/resume", tags=["Simulation"], response_model=M.SimActionResponse)
def resume_simulation(session_id: str) -> Any:
    return _transition(session_id, "resume", "running", {"paused"})


@app.post("/api/v1/simulations/{session_id}/reset", tags=["Simulation"], response_model=M.SimActionResponse)
def reset_simulation(session_id: str) -> Any:
    return _transition(session_id, "reset", "initialized", None)


@app.post("/api/v1/simulations/{session_id}/stop", tags=["Simulation"], response_model=M.SimActionResponse)
def stop_simulation(session_id: str) -> Any:
    return _transition(session_id, "stop", "stopped", None)


@app.get("/api/v1/simulations/{session_id}/state", tags=["Simulation"], response_model=M.FireStateSnapshot)
def get_simulation_state(session_id: str) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    return SESSIONS[session_id]["state"]


@app.get(
    "/api/v1/simulations/{session_id}/history",
    tags=["Simulation"],
    response_model=M.SimulationStepHistoryResponse,
)
def get_simulation_history(
    session_id: str,
    include_deltas: bool = Query(default=True),
    from_step: int = Query(default=0, ge=0),
    to_step: int | None = Query(default=None, ge=0),
) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    sid = SESSIONS[session_id]["scenario_id"]
    hist = _load_json(SCENARIOS_ROOT / sid / "history.json")
    pts = [p for p in hist["points"] if p["step_index"] >= from_step and (to_step is None or p["step_index"] <= to_step)]
    if not include_deltas:
        pts = [{**p, "delta": None} for p in pts]
    return {**hist, "session_id": session_id, "total_steps": len(pts), "points": pts}


@app.post(
    "/api/v1/simulations/{session_id}/interventions",
    tags=["Simulation"],
    response_model=M.InterventionApplyResponse,
)
def apply_intervention(session_id: str, req: M.InterventionApplyRequest) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    if req.action_type == M.InterventionActionType.BURNOUT:
        return _error_response(
            501,
            "INTERVENTION_NOT_IMPLEMENTED",
            "Intervention action 'burnout' raises NotImplementedError in WildfireSimEnv v1.",
            field="action_type",
            details={"supported": ["control_line", "retardant", "water"]},
        )
    sess = SESSIONS[session_id]
    unique_count = len(set(zip(req.rows, req.cols)))
    return M.InterventionApplyResponse(
        session_id=session_id,
        step_index=sess["current_step"],
        action_type=req.action_type,
        cells_requested=len(req.rows),
        cells_modified=unique_count,
        effective_strength=req.strength,
        data_origin=M.DataOrigin.SYNTHETIC_MOCK,
        message=f"[MOCK] Accepted {req.action_type.value} on {unique_count} deduplicated cell(s).",
    ).model_dump(mode="json")


# ---------------------------------------------------------------------------
# Provisional CONTAIN
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/simulations/{session_id}/resources",
    tags=["CONTAIN (Provisional)"],
    response_model=M.ResourceConfig,
)
def get_resources(session_id: str) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    return SESSIONS[session_id].get("resources") or M.ResourceConfig().model_dump(mode="json")


@app.put(
    "/api/v1/simulations/{session_id}/resources",
    tags=["CONTAIN (Provisional)"],
    response_model=M.ResourceConfig,
)
def update_resources(session_id: str, req: M.ResourceConfigUpdateRequest) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    res = req.resources.model_dump(mode="json")
    SESSIONS[session_id]["resources"] = res
    return res


@app.get("/api/v1/simulations/{session_id}/agents", tags=["CONTAIN (Provisional)"])
def get_agents(session_id: str) -> Any:
    if session_id not in SESSIONS:
        return _error_response(404, "SESSION_NOT_FOUND", f"Session '{session_id}' not found.", field="session_id")
    sid = SESSIONS[session_id]["scenario_id"]
    cpath = SCENARIOS_ROOT / sid / "contain.json"
    if not cpath.is_file():
        return []
    return _load_json(cpath)["agents"]


@app.post(
    "/api/v1/contain/optimize",
    tags=["CONTAIN (Provisional)"],
    response_model=M.ContainOptimizationResponse,
)
def optimize_contain(req: M.ContainOptimizationRequest) -> Any:
    cpath = SCENARIOS_ROOT / req.scenario_id / "contain.json"
    if cpath.is_file():
        return _load_json(cpath)
    if req.scenario_id in SCENARIO_IDS:
        return _load_json(SCENARIOS_ROOT / "firefighting_intervention" / "contain.json")
    return _error_response(
        404,
        "SCENARIO_NOT_FOUND",
        f"Scenario '{req.scenario_id}' not found.",
        field="scenario_id",
    )


@app.get(
    "/api/v1/contain/plans/{scenario_id}",
    tags=["CONTAIN (Provisional)"],
    response_model=M.ContainOptimizationResponse,
)
def get_contain_plan(scenario_id: str) -> Any:
    cpath = SCENARIOS_ROOT / scenario_id / "contain.json"
    if not cpath.is_file():
        return _error_response(
            404,
            "CONTAIN_PLAN_NOT_FOUND",
            f"No provisional CONTAIN fixture for '{scenario_id}'. Try 'firefighting_intervention', 'limited_resources', or 'resource_exhausted'.",
            field="scenario_id",
        )
    return _load_json(cpath)


# ---------------------------------------------------------------------------
# WebSocket Real-Time Simulation Stream
# ---------------------------------------------------------------------------


@app.websocket("/api/v1/ws/simulations/{session_id}")
async def ws_simulation_stream(
    websocket: WebSocket,
    session_id: str,
    playback_speed: float = Query(default=DEFAULT_PLAYBACK_SPEED, gt=0.0, le=60.0),
    last_seq: int = Query(default=0, ge=0),
) -> None:
    """Replay the deterministic multi-step mock simulation event sequence."""
    await websocket.accept()
    events: list[dict[str, Any]] = _load_json(WS_ROOT / "simulation_timeline_events.json")
    paused = False
    speed = playback_speed

    async def poll_client() -> bool:
        nonlocal paused, speed
        try:
            raw = await asyncio.wait_for(websocket.receive_text(), timeout=0.01)
            msg = json.loads(raw)
            cmd = msg.get("command")
            if cmd == "pause":
                paused = True
            elif cmd == "resume":
                paused = False
            elif cmd == "set_playback_speed" and float(msg.get("playback_speed", 0)) > 0:
                speed = min(60.0, float(msg["playback_speed"]))
            elif cmd == "ping":
                await websocket.send_json(
                    {
                        "event_id": f"hb-{uuid.uuid4().hex[:6]}",
                        "event_type": "heartbeat",
                        "session_id": session_id,
                        "seq": 0,
                        "wall_clock_utc": _now_utc(),
                        "simulation_time_min": 0.0,
                        "simulation_timestamp_utc": None,
                        "playback_speed": speed,
                        "data_origin": "synthetic_mock",
                        "is_provisional": False,
                        "payload": {"server_time_utc": _now_utc()},
                    }
                )
        except asyncio.TimeoutError:
            pass
        except WebSocketDisconnect:
            return False
        return True

    try:
        for ev in events:
            if ev["seq"] <= last_seq:
                continue
            while paused:
                if not await poll_client():
                    return
                await asyncio.sleep(0.1)
            frame = dict(ev)
            frame["session_id"] = session_id
            frame["wall_clock_utc"] = _now_utc()
            frame["playback_speed"] = speed
            await websocket.send_json(frame)
            if not await poll_client():
                return
            await asyncio.sleep(max(0.05, 0.6 / speed))
        await websocket.close(code=1000)
    except WebSocketDisconnect:
        return
