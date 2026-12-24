"""Additive FastAPI router for Phase 10.3.5 satellite-driven REACT forecasting."""

from __future__ import annotations

import asyncio
import hmac
from functools import partial
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .acquisition import SatelliteAcquisitionError
from .schemas import (
    SatelliteDetectRequest,
    SatelliteForecastRequest,
    SatelliteHandoverRequest,
    SatelliteSearchRequest,
)

router = APIRouter(tags=["react-satellite"])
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
    svc = getattr(request.app.state, "react_satellite", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="Satellite REACT service is not initialized.")
    return svc


def _map_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, SatelliteAcquisitionError):
        return HTTPException(status_code=exc.status_code, detail=str(exc))
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc).strip("'\""))
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail=f"Satellite REACT request failed: {exc}")


@router.get("/api/v1/react/satellite/capabilities")
async def satellite_capabilities(request: Request, owner: str = Depends(_owner)) -> dict[str, Any]:
    _ = owner
    try:
        return _svc(request).capabilities()
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/satellite/scenes/search")
async def satellite_search_scenes(
    body: SatelliteSearchRequest, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    _ = owner
    svc = _svc(request)
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(svc._executor, partial(svc.search_scenes, body))
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/satellite/detections")
async def satellite_start_detection(
    body: SatelliteDetectRequest, request: Request, owner: str = Depends(_owner)
):
    svc = _svc(request)
    try:
        if body.sync:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(
                svc._executor, partial(svc.submit_detection, body, owner)
            )
        job = svc.submit_detection(body, owner)
        return JSONResponse(status_code=202, content=job)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}")
async def satellite_detection_status(
    detection_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_detection_job(detection_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/result")
async def satellite_detection_result(
    detection_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_detection_result(detection_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/comparison")
async def satellite_detection_comparison(
    detection_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_detection_comparison(detection_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/images/original-rgb.png")
async def satellite_detection_original_rgb(
    detection_id: str,
    request: Request,
    download: bool = Query(default=False),
    owner: str = Depends(_owner),
):
    try:
        png, filename, headers = _svc(request).get_detection_image(detection_id, owner, "original_rgb")
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return Response(content=png, media_type="image/png", headers=headers)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/images/fire-overlay.png")
async def satellite_detection_fire_overlay(
    detection_id: str,
    request: Request,
    owner: str = Depends(_owner),
):
    try:
        png, _filename, headers = _svc(request).get_detection_image(detection_id, owner, "fire_overlay")
        return Response(content=png, media_type="image/png", headers=headers)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/images/annotated-rgb.png")
async def satellite_detection_annotated_rgb(
    detection_id: str,
    request: Request,
    opacity: float = Query(default=0.72, ge=0.0, le=1.0),
    download: bool = Query(default=False),
    owner: str = Depends(_owner),
):
    try:
        png, filename, headers = _svc(request).get_detection_image(
            detection_id, owner, "annotated_rgb", opacity=opacity
        )
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return Response(content=png, media_type="image/png", headers=headers)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/detections/{detection_id}/compatibility")
async def satellite_detection_compatibility(
    detection_id: str,
    request: Request,
    region_id: int | None = Query(default=None, ge=1, le=5000),
    weather_forcing_mode: str = Query(default="issue_persistence"),
    horizon_hours: int = Query(default=24, ge=12, le=48),
    offline_only: bool = Query(default=False),
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    svc = _svc(request)
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            svc._executor,
            partial(
                svc.preview_compatibility,
                detection_id,
                owner,
                region_id=region_id,
                weather_forcing_mode=weather_forcing_mode,
                horizon_hours=horizon_hours,
                offline_only=offline_only,
            ),
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/satellite/forecasts")
async def satellite_start_forecast(
    body: SatelliteForecastRequest, request: Request, owner: str = Depends(_owner)
):
    svc = _svc(request)
    try:
        if body.sync:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(
                svc._executor, partial(svc.submit_forecast, body, owner)
            )
        job = svc.submit_forecast(body, owner)
        return JSONResponse(status_code=202, content=job)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/forecasts/{forecast_id}")
async def satellite_forecast_status(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_forecast_job(forecast_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/forecasts/{forecast_id}/result")
async def satellite_forecast_result(
    forecast_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_forecast_result(forecast_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.post("/api/v1/react/satellite/forecasts/{forecast_id}/contain-handover")
async def satellite_create_handover(
    forecast_id: str,
    body: SatelliteHandoverRequest,
    request: Request,
    owner: str = Depends(_owner),
) -> dict[str, Any]:
    try:
        return _svc(request).create_contain_handover(
            forecast_id, owner, frame_index=body.frame_index
        )
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.get("/api/v1/react/satellite/handovers/{handover_id}")
async def satellite_get_handover(
    handover_id: str, request: Request, owner: str = Depends(_owner)
) -> dict[str, Any]:
    try:
        return _svc(request).get_handover_metadata(handover_id, owner)
    except Exception as exc:
        raise _map_exc(exc) from exc


@router.websocket("/api/v1/ws/react/satellite/jobs/{job_id}")
async def satellite_job_socket(websocket: WebSocket, job_id: str):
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
    svc = getattr(websocket.app.state, "react_satellite", None)
    if svc is None:
        await websocket.close(code=1011)
        return
    snap = None
    try:
        snap = svc.get_detection_job(job_id, owner) if job_id.startswith("det-") else svc.get_forecast_job(job_id, owner)
    except KeyError:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    svc.register_socket(job_id, websocket)
    try:
        await websocket.send_json(snap)
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "heartbeat"})
    except WebSocketDisconnect:
        pass
    finally:
        svc.unregister_socket(job_id, websocket)
