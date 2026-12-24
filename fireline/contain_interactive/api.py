"""Additive FastAPI router for Phase 10.4 interactive CONTAIN workspace."""

from __future__ import annotations

import asyncio
import hmac
from functools import partial
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .schemas import (
    AutoPlaceRequest,
    ImportHandoverRequest,
    LoadHistoricalScenarioRequest,
    LoadSyntheticScenarioRequest,
    StartContainRunRequest,
    ValidateResourcesRequest,
)

router = APIRouter(tags=["contain-interactive"])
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
    svc = getattr(request.app.state, "contain_interactive", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="Interactive CONTAIN service is not initialized.")
    return svc


def _map_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc).strip("'\""))
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail=f"Interactive CONTAIN request failed: {exc}")


@router.get("/api/v1/contain/interactive/capabilities")
async def contain_capabilities(request: Request, owner: str = Depends(_owner)) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).capabilities()
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/scenarios/synthetic")
async def list_synthetic_scenarios(request: Request, owner: str = Depends(_owner)) -> dict[str, Any]:
    _ = owner
    return {"items": _svc(request).list_synthetic_fixtures()}


@router.post("/api/v1/contain/interactive/scenarios/import-handover")
async def import_handover_scenario(
    body: ImportHandoverRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    svc = _svc(request)
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(svc._executor, partial(svc.import_handover, body.handover_id, owner))
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/scenarios/historical")
async def load_historical_scenario(
    body: LoadHistoricalScenarioRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    svc = _svc(request)
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            svc._executor, partial(svc.load_historical, body.incident_id, body.checkpoint_index, owner)
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/scenarios/synthetic")
async def load_synthetic_scenario(
    body: LoadSyntheticScenarioRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    svc = _svc(request)
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(svc._executor, partial(svc.load_synthetic, body.name, owner))
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/scenarios/{scenario_ref}")
async def get_scenario_details(
    scenario_ref: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_scenario_summary(scenario_ref, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/scenarios/{scenario_ref}/overlay/{layer}.png")
async def get_scenario_overlay_png(
    scenario_ref: str, layer: str, request: Request, owner: str = Depends(_owner)
) -> Response:
    try:
        data = _svc(request).get_scenario_overlay_png(scenario_ref, layer, owner)
        return Response(content=data, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/scenarios/{scenario_ref}/inspect-cell")
async def inspect_scenario_cell(
    scenario_ref: str,
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    request: Request = None,  # type: ignore[assignment]
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    try:
        return _svc(request).inspect_cell(scenario_ref, lat, lon, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/scenarios/{scenario_ref}/resources/auto-place")
async def auto_place_resources(
    scenario_ref: str, body: AutoPlaceRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).auto_place(scenario_ref, body, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/scenarios/{scenario_ref}/resources/validate")
async def validate_resource_config(
    scenario_ref: str, body: ValidateResourcesRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).validate_resources(scenario_ref, body.fleet, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/runs", status_code=202)
async def start_contain_run(
    body: StartContainRunRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).start_run(body, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/status")
async def get_contain_run_status(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_status(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/contain/interactive/runs/{run_id}/cancel")
async def cancel_contain_run(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).cancel_run(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/result")
async def get_contain_run_result(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_result(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/frames")
async def get_contain_run_frames(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_frames_manifest(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}")
async def get_contain_run_frame(
    run_id: str, step_index: int, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_frame(run_id, step_index, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}/overlay/{kind}.png")
async def get_contain_frame_overlay(
    run_id: str, step_index: int, kind: str, request: Request, owner: str = Depends(_owner)
) -> Response:
    try:
        data = _svc(request).get_run_frame_png(run_id, step_index, kind, owner)
        return Response(content=data, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/agents")
async def get_contain_run_agents(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_agents(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/interventions")
async def get_contain_run_interventions(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_interventions(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/assignments")
async def get_contain_run_assignments(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_assignments(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/resources")
async def get_contain_run_resources(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_resources(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/contain/interactive/runs/{run_id}/comparison")
async def get_contain_run_comparison(
    run_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_run_comparison(run_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.websocket("/api/v1/ws/contain/runs/{run_id}")
async def contain_run_socket(websocket: WebSocket, run_id: str):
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
    svc = getattr(websocket.app.state, "contain_interactive", None)
    if svc is None:
        await websocket.close(code=1011)
        return
    try:
        status = svc.get_run_status(run_id, owner)
    except KeyError:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    svc.register_socket(run_id, websocket)
    try:
        await websocket.send_json(status)
        while True:
            msg = await websocket.receive_json()
            if isinstance(msg, dict) and msg.get("type") == "ping":
                await websocket.send_json({"event_type": "heartbeat", "run_id": run_id})
            elif isinstance(msg, dict) and msg.get("type") == "cancel":
                st = svc.cancel_run(run_id, owner)
                await websocket.send_json(st)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        svc.unregister_socket(run_id, websocket)
