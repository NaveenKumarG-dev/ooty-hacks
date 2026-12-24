"""Additive FastAPI router for Phase 10.3 historical wildfire forecasting (REACT).

Mounted cleanly under `/api/v1/react/historical` and `/api/v1/ws/react/historical`
without modifying existing `/api/v1/react/forecast`, PREVENT, CONTAIN, or BLACKOUT routes.
"""

from __future__ import annotations

import hmac
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .allowlist import HoldoutAccessError, InvalidIdentifierError
from .schemas import HandoverCreateRequest, HistoricalForecastRequest

router = APIRouter(tags=["react-historical"])
_bearer = HTTPBearer(auto_error=False)


def _local_peer(host: str | None) -> bool:
    return host in {"127.0.0.1", "::1", "localhost", "testclient"}


async def _owner(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    expected = getattr(request.app.state, "api_token", None)
    if expected:
        supplied = (
            credentials.credentials
            if credentials and credentials.scheme.lower() == "bearer"
            else request.cookies.get("fireline_token", "")
        )
        if hmac.compare_digest(supplied, expected):
            return "operator"
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")
    if request.client is not None and _local_peer(request.client.host):
        return "local"
    raise HTTPException(status_code=503, detail="Configure FIRELINE_API_TOKEN before remote access.")


def _svc(request: Request):
    svc = getattr(request.app.state, "react_historical", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="Historical REACT service is not initialized.")
    return svc


def _map_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, HoldoutAccessError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, InvalidIdentifierError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc).strip("'\""))
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail="Requested historical incident data is unavailable.")
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail="Historical REACT request failed.")


@router.get("/api/v1/react/historical/capabilities")
async def react_historical_capabilities(request: Request, owner: str = Depends(_owner)) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).capabilities()
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/incidents")
async def list_historical_incidents(
    request: Request,
    q: str | None = Query(default=None, max_length=80),
    year: int | None = Query(default=None, ge=2000, le=2030),
    fire_type: str | None = Query(default=None, max_length=40),
    macro_region: str | None = Query(default=None, max_length=40),
    exposure: str | None = Query(default=None, max_length=50),
    eligible_only: bool = Query(default=False),
    has_eval_only: bool = Query(default=False),
    showcase_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).catalogue.list_incidents(
            q=q,
            year=year,
            fire_type=fire_type,
            macro_region=macro_region,
            exposure=exposure,
            eligible_only=eligible_only,
            has_eval_only=has_eval_only,
            showcase_only=showcase_only,
            page=page,
            page_size=page_size,
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/incidents/{incident_id}")
async def get_historical_incident(
    incident_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).catalogue.get_incident(incident_id)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/incidents/{incident_id}/checkpoints")
async def get_historical_checkpoints(
    incident_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).catalogue.get_checkpoints(incident_id)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/incidents/{incident_id}/environment")
async def get_historical_environment(
    incident_id: str,
    request: Request,
    checkpoint_index: int = Query(default=0, ge=0, le=500),
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    _ = owner
    svc = _svc(request)
    try:
        import asyncio
        from functools import partial

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            svc._executor, partial(svc.get_environment_payload, incident_id, checkpoint_index)
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/historical/forecasts")
async def start_historical_forecast(
    body: HistoricalForecastRequest,
    request: Request,
    owner: str = Depends(_owner),
):
    svc = _svc(request)
    try:
        if body.sync:
            import asyncio
            from functools import partial

            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(
                svc._executor, partial(svc.submit_forecast, body, owner)
            )
        job = svc.submit_forecast(body, owner)
        status_code = 200 if job["status"] == "completed" else 202
        return JSONResponse(status_code=status_code, content=job)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/forecasts/{forecast_id}")
async def get_historical_forecast_status(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_job(forecast_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/historical/forecasts/{forecast_id}/cancel")
async def cancel_historical_forecast(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).cancel_job(forecast_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/forecasts/{forecast_id}/frames")
async def get_historical_forecast_frames(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_frames(forecast_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/forecasts/{forecast_id}/evaluation")
async def get_historical_forecast_evaluation(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    svc = _svc(request)
    try:
        import asyncio
        from functools import partial

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            svc._executor, partial(svc.get_evaluation, forecast_id, owner)
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/historical/forecasts/{forecast_id}/contain-handover")
async def create_historical_contain_handover(
    forecast_id: str,
    body: HandoverCreateRequest,
    request: Request,
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    try:
        return _svc(request).create_contain_handover(
            forecast_id, owner, frame_index=body.frame_index
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/forecasts/{forecast_id}/contain-handover")
async def get_historical_contain_handover_default(
    forecast_id: str,
    request: Request,
    frame_index: int = Query(default=0, ge=0, le=4),
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    try:
        return _svc(request).create_contain_handover(
            forecast_id, owner, frame_index=frame_index
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/historical/handovers/{handover_id}")
async def get_historical_handover_by_id(
    handover_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_handover(handover_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.websocket("/api/v1/ws/react/historical/forecasts/{forecast_id}")
async def historical_forecast_socket(websocket: WebSocket, forecast_id: str):
    expected = getattr(websocket.app.state, "api_token", None)
    auth = websocket.headers.get("authorization", "")
    supplied = (
        auth[7:]
        if auth.lower().startswith("bearer ")
        else websocket.cookies.get("fireline_token", "")
    )
    local = websocket.client is not None and _local_peer(websocket.client.host)
    if (expected and not hmac.compare_digest(supplied, expected)) or (not expected and not local):
        await websocket.close(code=4401)
        return
    owner = "operator" if expected else "local"
    svc = getattr(websocket.app.state, "react_historical", None)
    if svc is None:
        await websocket.close(code=1011)
        return
    try:
        snap = svc.get_job(forecast_id, owner)
    except (InvalidIdentifierError, KeyError):
        await websocket.close(code=4404)
        return
    await websocket.accept()
    svc.register_socket(forecast_id, websocket)
    try:
        await websocket.send_json(snap)
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "heartbeat"})
    except WebSocketDisconnect:
        pass
    finally:
        svc.unregister_socket(forecast_id, websocket)
