"""FastAPI transport for the verified offline FIRELINE integration pipeline."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import partial
import hmac
import json
import logging
import os
from pathlib import Path
import re
from threading import Lock
from typing import Any, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_VERSION = "1.1.0"
logger = logging.getLogger("fireline.backend")
bearer = HTTPBearer(auto_error=False)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class BackendError(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = {
            "error": {"code": code, "message": message, "field": field, "details": {}},
            "request_id": "req-" + uuid4().hex,
            "timestamp_utc": _utc_now(),
            "contract_version": CONTRACT_VERSION,
        }


def _error(status: int, code: str, message: str, request_id: str, field: str | None = None):
    return JSONResponse(
        status_code=status,
        content={
            "error": {"code": code, "message": message, "field": field, "details": {}},
            "request_id": request_id,
            "timestamp_utc": _utc_now(),
            "contract_version": CONTRACT_VERSION,
        },
    )


def _local_peer(request: Request) -> bool:
    return request.client is not None and request.client.host in {
        "127.0.0.1", "::1", "localhost", "testclient"
    }


async def authenticated_owner(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    expected = request.app.state.api_token
    if expected:
        supplied = (
            credentials.credentials
            if credentials and credentials.scheme.lower() == "bearer"
            else request.cookies.get("fireline_token", "")
        )
        if hmac.compare_digest(supplied, expected):
            return "operator"
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")
    if _local_peer(request):
        return "local"
    raise HTTPException(status_code=503, detail="Configure FIRELINE_API_TOKEN before remote access.")


def create_app(
    *,
    pipeline_factory=None,
    archive: str | Path | None = None,
    inputs_dir: str | Path | None = None,
    api_token: str | None = None,
    max_workers: int = 2,
    max_sessions: int | None = None,
    max_jobs: int | None = None,
) -> FastAPI:
    """Create the service; load models and register scenarios in lifespan startup."""
    archive_path = Path(archive or os.getenv("FIRELINE_ARCHIVE", ROOT / "releases/phase52_v4.zip"))
    if not archive_path.is_absolute():
        archive_path = ROOT / archive_path
    scenario_dir = Path(inputs_dir or os.getenv("FIRELINE_INPUTS_DIR", ROOT / "integration/phase6/inputs"))
    if not scenario_dir.is_absolute():
        scenario_dir = ROOT / scenario_dir
    configured_token = api_token if api_token is not None else os.getenv("FIRELINE_API_TOKEN")
    session_limit = max(1, max_sessions if max_sessions is not None else int(os.getenv("FIRELINE_MAX_SESSIONS", "64")))
    job_limit = max(1, max_jobs if max_jobs is not None else int(os.getenv("FIRELINE_MAX_JOBS", "128")))
    origins = [
        origin.strip()
        for origin in os.getenv(
            "FIRELINE_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from concurrent.futures import ThreadPoolExecutor
        if pipeline_factory is None:
            import torch

            torch.set_num_threads(max(1, int(os.getenv("FIRELINE_TORCH_THREADS", "2"))))
            from fireline.integration import Pipeline

            factory = Pipeline
        else:
            factory = pipeline_factory

        executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="fireline")
        service = None
        try:
            def initialize_pipeline():
                if not archive_path.is_file():
                    logger.error("Model archive not found: %s (set FIRELINE_ARCHIVE)", archive_path)
                    raise FileNotFoundError(f"Model archive not found: {archive_path}")
                pipeline = factory(archive=archive_path)
                try:
                    for path in sorted(scenario_dir.glob("*.json")):
                        with path.open("r", encoding="utf-8") as handle:
                            pipeline.register(json.load(handle))
                except Exception:
                    pipeline.close()
                    raise
                return pipeline

            loop = asyncio.get_running_loop()
            service = await loop.run_in_executor(executor, initialize_pipeline)
            app.state.pipeline = service
            app.state.executor = executor
            app.state.state_lock = Lock()
            app.state.sessions = {}
            app.state.session_owners = {}
            app.state.jobs = {}
            app.state.job_owners = {}
            app.state.sockets = {}
            app.state.forecast_cache = {}
            app.state.forecast_lock = Lock()
            # Additive Phase 10.3: Historical REACT forecasting service reusing single Pipeline instance.
            from fireline.react_historical.service import HistoricalReactService

            hist_service = HistoricalReactService(pipeline=service, repo_root=ROOT, max_workers=max_workers)
            hist_service.bind_loop(loop)
            app.state.react_historical = hist_service
            # Additive Phase 10.3.5: Satellite-driven REACT detection & forecasting service.
            from fireline.react_satellite.service import SatelliteReactService

            sat_service = SatelliteReactService(
                pipeline=service,
                repo_root=ROOT,
                max_workers=max_workers,
                detection_device=os.getenv("FIRELINE_DETECTION_DEVICE", "cpu"),
            )
            sat_service.bind_loop(loop)
            app.state.react_satellite = sat_service
            # Additive Phase 10.4: Interactive CONTAIN service wrapping canonical Simulation engine.
            from fireline.contain_interactive.service import InteractiveContainService

            contain_service = InteractiveContainService(
                repo_root=ROOT,
                hist_service=hist_service,
                sat_service=sat_service,
                max_workers=max_workers,
            )
            contain_service.bind_loop(loop)
            app.state.contain_interactive = contain_service
            yield
        finally:
            if hasattr(app.state, "contain_interactive") and app.state.contain_interactive is not None:
                app.state.contain_interactive.close()
                app.state.contain_interactive = None
            if hasattr(app.state, "react_satellite") and app.state.react_satellite is not None:
                app.state.react_satellite.close()
                app.state.react_satellite = None
            if hasattr(app.state, "react_historical") and app.state.react_historical is not None:
                app.state.react_historical.close()
                app.state.react_historical = None
            if hasattr(app.state, "sockets"):
                with app.state.state_lock:
                    app.state.sockets.clear()
                    app.state.sessions.clear()
                    app.state.session_owners.clear()
                    app.state.jobs.clear()
                    app.state.job_owners.clear()
            executor.shutdown(wait=True)
            if service is not None:
                service.close()

    app = FastAPI(title="FIRELINE API", version=CONTRACT_VERSION, lifespan=lifespan)
    app.state.api_token = configured_token
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        received = request.headers.get("X-Request-ID", "")
        request_id = received if re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", received) else "req-" + uuid4().hex
        request.state.request_id = request_id
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            status = getattr(exc, "status", None)
            body = getattr(exc, "body", None)
            if isinstance(status, int) and isinstance(body, dict) and "error" in body:
                body = dict(body)
                body["request_id"] = request_id
                response = JSONResponse(status_code=status, content=body)
                response.headers["X-Request-ID"] = request_id
                return response
            logger.exception("Unhandled request failure", extra={"request_id": request_id})
            response = _error(500, "INTERNAL_ERROR", "Processing failed.", request_id)
            response.headers["X-Request-ID"] = request_id
            return response

    @app.exception_handler(BackendError)
    async def backend_error_handler(request: Request, exc: BackendError):
        body = dict(exc.body)
        body["request_id"] = getattr(request.state, "request_id", None) or body.get("request_id")
        return JSONResponse(status_code=exc.status, content=body)

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        code = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND"}.get(exc.status_code, "HTTP_ERROR")
        return _error(
            exc.status_code,
            code,
            str(exc.detail),
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
        )

    @app.exception_handler(ValidationError)
    async def pydantic_error_handler(request: Request, exc: ValidationError):
        first = exc.errors(include_url=False, include_input=False)[0]
        field = ".".join(str(item) for item in first["loc"]) or None
        return _error(
            422,
            "INVALID_INPUT",
            first["msg"],
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
            field,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        status = getattr(exc, "status", None)
        body = getattr(exc, "body", None)
        if isinstance(status, int) and isinstance(body, dict) and "error" in body:
            body = dict(body)
            body["request_id"] = getattr(request.state, "request_id", None) or body.get("request_id")
            return JSONResponse(status_code=status, content=body)
        logger.exception("Unhandled request failure", exc_info=exc)
        return _error(
            500,
            "INTERNAL_ERROR",
            "Processing failed. Inspect server logs using the request ID.",
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
        )

    async def in_worker(function, *args, **kwargs):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(app.state.executor, partial(function, *args, **kwargs))

    def submit_job(function, args, owner):
        job_id = "job-" + uuid4().hex
        entry = {
            "job_id": job_id,
            "status": "queued",
            "created_at_utc": _utc_now(),
            "updated_at_utc": _utc_now(),
            "result": None,
            "error": None,
        }
        with app.state.state_lock:
            if len(app.state.jobs) >= job_limit:
                finished = [
                    jid
                    for jid, meta in app.state.jobs.items()
                    if meta["status"] in ("succeeded", "failed")
                ]
                for jid in finished[: max(1, len(app.state.jobs) - job_limit + 1)]:
                    app.state.jobs.pop(jid, None)
                    app.state.job_owners.pop(jid, None)
                if len(app.state.jobs) >= job_limit:
                    raise BackendError(429, "TOO_MANY_JOBS", "Background job queue is full.")
            app.state.jobs[job_id] = entry
            app.state.job_owners[job_id] = owner

        def execute():
            entry["status"] = "running"
            entry["updated_at_utc"] = _utc_now()
            try:
                entry["result"] = function(*args)
                entry["status"] = "succeeded"
            except Exception as exc:
                entry["status"] = "failed"
                entry["error"] = getattr(exc, "body", None) or {
                    "error": {"code": "JOB_FAILED", "message": "Job processing failed."}
                }
                logger.exception("Background job failed", extra={"job_id": job_id})
            finally:
                entry["updated_at_utc"] = _utc_now()

        app.state.executor.submit(execute)
        return {key: value for key, value in entry.items() if key not in ("result", "error")}

    def get_session(session_id: str, owner: str):
        with app.state.state_lock:
            session = app.state.sessions.get(session_id)
            if session is None or app.state.session_owners.get(session_id) != owner:
                raise BackendError(404, "NOT_FOUND", "Unknown simulation session.", "session_id")
            return session

    async def publish(session_id: str):
        with app.state.state_lock:
            session = app.state.sessions.get(session_id)
            targets = tuple(app.state.sockets.get(session_id, ()))
        if session is None or not targets:
            return
        frame = await in_worker(session.frame)
        dead = []
        for socket in targets:
            try:
                await socket.send_json(frame)
            except Exception:
                dead.append(socket)
        if dead:
            with app.state.state_lock:
                sock_set = app.state.sockets.get(session_id)
                if sock_set is not None:
                    for socket in dead:
                        sock_set.discard(socket)

    @app.get("/api/v1/health")
    async def health():
        pipeline = getattr(app.state, "pipeline", None)
        if pipeline is None:
            return _error(503, "MODEL_UNAVAILABLE", "Pipeline is not initialized.", "health")
        return await in_worker(pipeline.health)

    @app.get("/api/v1/capabilities")
    async def capabilities(owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.capabilities)

    @app.get("/api/v1/jobs/{job_id}")
    async def get_job(job_id: str, owner: str = Depends(authenticated_owner)):
        job = app.state.jobs.get(job_id)
        if job is None or app.state.job_owners.get(job_id) != owner:
            raise BackendError(404, "NOT_FOUND", "Unknown job.", "job_id")
        return dict(job)

    @app.get("/api/v1/scenarios")
    async def scenarios(owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.scenarios)

    @app.get("/api/v1/scenarios/{scenario_id}/environment")
    async def scenario_environment(scenario_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.environment, scenario_id)

    @app.get("/api/v1/scenarios/{scenario_id}")
    async def scenario_summary(scenario_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.summary, scenario_id)

    @app.post("/api/v1/prevent/analyze")
    async def prevent_analyze(body: dict[str, Any], owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.prevent, body)

    @app.get("/api/v1/prevent/scenarios/{scenario_id}")
    async def prevent_scenario(
        scenario_id: str,
        include_factors: bool = True,
        owner: str = Depends(authenticated_owner),
    ):
        return await in_worker(
            app.state.pipeline.prevent,
            {"scenario_id": scenario_id, "include_factors": include_factors},
        )

    @app.post("/api/v1/prevent/ignition-probability")
    async def ignition_probability(owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.ignition_probability)

    @app.post("/api/v1/prevent/proxy/fire-day")
    async def fire_day_proxy(body: dict[str, Any], owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.proxy, body)

    @app.post("/api/v1/prevent/recorded-start")
    async def recorded_start(body: dict[str, Any], owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.recorded_start, body)

    @app.post("/api/v1/react/forecast")
    async def forecast(body: dict[str, Any], owner: str = Depends(authenticated_owner)):
        return await in_worker(app.state.pipeline.forecast, body)

    @app.get("/api/v1/react/forecasts/{scenario_id}")
    async def cached_forecast(
        scenario_id: str,
        source: Literal["mock", "model_generated"] = "model_generated",
        owner: str = Depends(authenticated_owner),
    ):
        if source == "mock":
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", scenario_id) or "2024" in scenario_id or "holdout" in scenario_id.lower():
                raise BackendError(403, "LOCKED_HOLDOUT", "Locked scenario.", "scenario_id")
            fixture = ROOT / "integration/mocks/scenarios" / scenario_id / "react.json"
            if not fixture.is_file():
                raise BackendError(404, "NOT_FOUND", "No mock forecast is available.", "scenario_id")
            with fixture.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        body = {"scenario_id": scenario_id}
        key = ("phase52_v4", source, json.dumps(body, sort_keys=True))
        with app.state.forecast_lock:
            cached = app.state.forecast_cache.get(key)
        if cached is not None:
            return cached
        result = await in_worker(app.state.pipeline.forecast, body)
        with app.state.forecast_lock:
            app.state.forecast_cache[key] = result
        return result

    @app.post("/api/v1/simulations", status_code=201)
    async def create_simulation(body: dict[str, Any], owner: str = Depends(authenticated_owner)):
        with app.state.state_lock:
            if len(app.state.sessions) >= session_limit:
                raise BackendError(
                    429,
                    "TOO_MANY_SESSIONS",
                    f"Maximum active simulation sessions ({session_limit}) reached. Delete an old session.",
                )
        session = await in_worker(app.state.pipeline.simulation, body)
        with app.state.state_lock:
            app.state.sessions[session.id] = session
            app.state.session_owners[session.id] = owner
        return await in_worker(session.snapshot)

    @app.delete("/api/v1/simulations/{session_id}")
    async def delete_simulation(session_id: str, owner: str = Depends(authenticated_owner)):
        with app.state.state_lock:
            if session_id not in app.state.sessions or app.state.session_owners.get(session_id) != owner:
                raise BackendError(404, "NOT_FOUND", "Unknown simulation session.", "session_id")
            app.state.sessions.pop(session_id, None)
            app.state.session_owners.pop(session_id, None)
            app.state.sockets.pop(session_id, None)
        return {"deleted": True, "session_id": session_id}

    @app.get("/api/v1/simulations/compare")
    async def compare_simulations(
        session_id: str = Query(min_length=1),
        owner: str = Depends(authenticated_owner),
    ):
        return await in_worker(get_session(session_id, owner).compare)

    @app.get("/api/v1/simulations")
    async def list_simulations(owner: str = Depends(authenticated_owner)):
        ids = [sid for sid, value in app.state.session_owners.items() if value == owner]
        return [await in_worker(app.state.sessions[sid].snapshot) for sid in ids]

    @app.get("/api/v1/simulations/{session_id}")
    async def simulation_snapshot(session_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(get_session(session_id, owner).snapshot)

    @app.post("/api/v1/simulations/{session_id}/step")
    async def simulation_step(
        session_id: str,
        body: dict[str, Any] | None = None,
        owner: str = Depends(authenticated_owner),
    ):
        result = await in_worker(get_session(session_id, owner).step, body)
        await publish(session_id)
        return result

    @app.get("/api/v1/simulations/{session_id}/state")
    async def simulation_state(session_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(get_session(session_id, owner).state)

    @app.get("/api/v1/simulations/{session_id}/history")
    async def simulation_history(
        session_id: str,
        include_deltas: bool = True,
        from_step: int | None = Query(default=None, ge=0),
        to_step: int | None = Query(default=None, ge=0),
        owner: str = Depends(authenticated_owner),
    ):
        history = await in_worker(get_session(session_id, owner).history, include_deltas)
        history["points"] = [
            point for point in history["points"]
            if (from_step is None or point["step_index"] >= from_step)
            and (to_step is None or point["step_index"] <= to_step)
        ]
        history["total_steps"] = len(history["points"])
        return history

    @app.post("/api/v1/simulations/{session_id}/interventions")
    async def simulation_intervention(
        session_id: str, body: dict[str, Any], owner: str = Depends(authenticated_owner)
    ):
        result = await in_worker(get_session(session_id, owner).intervene, body)
        await publish(session_id)
        return result

    @app.get("/api/v1/simulations/{session_id}/resources")
    async def simulation_resources(session_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(get_session(session_id, owner).inventory)

    @app.put("/api/v1/simulations/{session_id}/resources")
    async def update_simulation_resources(
        session_id: str, body: dict[str, Any], owner: str = Depends(authenticated_owner)
    ):
        result = await in_worker(get_session(session_id, owner).update_resources, body)
        await publish(session_id)
        return result

    @app.get("/api/v1/simulations/{session_id}/agents")
    async def simulation_agents(session_id: str, owner: str = Depends(authenticated_owner)):
        return (await in_worker(get_session(session_id, owner).inventory))["agents"]

    @app.post("/api/v1/simulations/{session_id}/outages")
    async def simulation_outage(
        session_id: str, body: dict[str, Any], owner: str = Depends(authenticated_owner)
    ):
        result = await in_worker(get_session(session_id, owner).outage, body)
        await publish(session_id)
        return result

    @app.get("/api/v1/simulations/{session_id}/layers")
    async def simulation_layers(session_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(get_session(session_id, owner).layers)

    @app.post("/api/v1/simulations/{session_id}/checkpoints")
    async def create_checkpoint(session_id: str, owner: str = Depends(authenticated_owner)):
        return await in_worker(get_session(session_id, owner).checkpoint)

    @app.post("/api/v1/simulations/{session_id}/restore")
    async def restore_checkpoint(
        session_id: str, body: dict[str, Any], owner: str = Depends(authenticated_owner)
    ):
        result = await in_worker(get_session(session_id, owner).restore, body)
        await publish(session_id)
        return result

    @app.delete("/api/v1/simulations/{session_id}/checkpoints/{checkpoint_id}")
    async def discard_checkpoint(
        session_id: str, checkpoint_id: str, owner: str = Depends(authenticated_owner)
    ):
        return await in_worker(
            get_session(session_id, owner).discard, {"checkpoint_id": checkpoint_id}
        )

    @app.post("/api/v1/simulations/{session_id}/{action}")
    async def simulation_transition(
        session_id: str,
        action: Literal["start", "pause", "resume", "reset", "stop"],
        body: dict[str, Any] | None = None,
        owner: str = Depends(authenticated_owner),
    ):
        transition = {"action": action} if body is None else body
        if transition.get("action") != action:
            raise BackendError(422, "INVALID_INPUT", "Transition body must match the action path.", "action")
        result = await in_worker(get_session(session_id, owner).transition, transition)
        await publish(session_id)
        return result

    @app.post("/api/v1/contain/optimize")
    async def optimize_containment(
        body: dict[str, Any],
        async_job: bool = False,
        owner: str = Depends(authenticated_owner),
    ):
        if async_job:
            job = submit_job(app.state.pipeline.optimize, (body,), owner)
            return JSONResponse(status_code=202, content=job)
        return await in_worker(app.state.pipeline.optimize, body)

    @app.get("/api/v1/contain/plans/{scenario_id}")
    async def containment_plan(
        scenario_id: str,
        session_id: str = Query(min_length=1),
        owner: str = Depends(authenticated_owner),
    ):
        session = get_session(session_id, owner)
        if (await in_worker(session.snapshot))["scenario_id"] != scenario_id:
            raise BackendError(404, "NOT_FOUND", "Session does not belong to this scenario.", "scenario_id")
        return await in_worker(session.contain)

    @app.get("/api/v1/contain/diagnostics/{scenario_id}")
    async def containment_diagnostics(
        scenario_id: str,
        session_id: str = Query(min_length=1),
        owner: str = Depends(authenticated_owner),
    ):
        session = get_session(session_id, owner)
        if (await in_worker(session.snapshot))["scenario_id"] != scenario_id:
            raise BackendError(404, "NOT_FOUND", "Session does not belong to this scenario.", "scenario_id")
        return await in_worker(session.diagnostics)

    # Additive Mission 01: THE BLACKOUT router (preserves all existing endpoints/schemas).
    from fireline.blackout.api import router as blackout_router
    app.include_router(blackout_router)

    # Additive Phase 10.2: Real-world geospatial PREVENT router (preserves all existing endpoints/schemas).
    from fireline.prevent_geospatial.api import router as prevent_geo_router
    app.include_router(prevent_geo_router)

    # Additive Phase 10.3: Historical interactive REACT forecasting router (preserves all existing endpoints/schemas).
    from fireline.react_historical.api import router as react_hist_router
    app.include_router(react_hist_router)

    # Additive Phase 10.3.5: Satellite-driven REACT detection & forecasting router.
    from fireline.react_satellite.api import router as react_sat_router
    app.include_router(react_sat_router)

    # Additive Phase 10.4: Interactive CONTAIN workspace router.
    from fireline.contain_interactive.api import router as contain_interactive_router
    app.include_router(contain_interactive_router)

    @app.websocket("/api/v1/ws/simulations/{session_id}")
    async def simulation_socket(
        websocket: WebSocket,
        session_id: str,
        playback_speed: float = Query(default=1.0, ge=0.25, le=60),
        last_seq: int = Query(default=0, ge=0),
        update_mode: Literal["delta", "full"] = "delta",
    ):
        expected = websocket.app.state.api_token
        authorization = websocket.headers.get("authorization", "")
        supplied = (
            authorization[7:]
            if authorization.lower().startswith("bearer ")
            else websocket.cookies.get("fireline_token", "")
        )
        local = websocket.client is not None and websocket.client.host in {
            "127.0.0.1", "::1", "localhost", "testclient"
        }
        if (expected and not hmac.compare_digest(supplied, expected)) or (not expected and not local):
            await websocket.close(code=4401)
            return
        owner = "operator" if expected else "local"
        try:
            session = get_session(session_id, owner)
        except BackendError:
            await websocket.close(code=4404)
            return
        await websocket.accept()
        with app.state.state_lock:
            app.state.sockets.setdefault(session_id, set()).add(websocket)
        try:
            snap = await in_worker(session.snapshot)
            latest_seq = snap["latest_seq"]
            force_full = update_mode == "full" or last_seq == 0 or last_seq != latest_seq
            frame = await in_worker(session.frame, force_full)
            frame["playback_speed"] = playback_speed
            await websocket.send_json(frame)
            while True:
                try:
                    message = await websocket.receive_json()
                except (ValueError, json.JSONDecodeError):
                    await websocket.send_json(
                        {"event_type": "error", "error": {"code": "INVALID_JSON", "message": "Expected a valid JSON object."}}
                    )
                    continue
                if not isinstance(message, dict):
                    await websocket.send_json(
                        {"event_type": "error", "error": {"code": "INVALID_COMMAND", "message": "Expected a JSON object."}}
                    )
                    continue
                command = message.get("type")
                if command == "ping":
                    await websocket.send_json(
                        {
                            "event_type": "heartbeat",
                            "session_id": session_id,
                            "server_time_utc": _utc_now(),
                        }
                    )
                elif command in ("request_snapshot", "resume_from_seq"):
                    frame = await in_worker(session.frame, True)
                    frame["playback_speed"] = playback_speed
                    await websocket.send_json(frame)
                elif command == "set_playback_speed":
                    speed = message.get("playback_speed")
                    if not isinstance(speed, (int, float)) or isinstance(speed, bool) or not 0.25 <= speed <= 60:
                        await websocket.send_json({"event_type": "error", "error": {"code": "INVALID_PLAYBACK_SPEED"}})
                        continue
                    playback_speed = float(speed)
                    frame = await in_worker(session.frame, True)
                    frame["playback_speed"] = playback_speed
                    await websocket.send_json(frame)
                elif command in ("pause", "resume", "stop", "reset"):
                    try:
                        await in_worker(session.transition, {"action": command})
                    except Exception as exc:
                        body = getattr(exc, "body", None) or {"code": "TRANSITION_FAILED", "message": "Lifecycle transition rejected."}
                        err_obj = body["error"] if isinstance(body, dict) and "error" in body else body
                        await websocket.send_json({"event_type": "error", "error": err_obj})
                        continue
                    await publish(session_id)
                else:
                    await websocket.send_json({"event_type": "error", "error": {"code": "UNKNOWN_COMMAND"}})
        except WebSocketDisconnect:
            pass
        finally:
            with app.state.state_lock:
                app.state.sockets.get(session_id, set()).discard(websocket)

    return app


app = create_app()