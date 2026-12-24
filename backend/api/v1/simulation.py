"""Legacy simulation session HTTP routes and WebSocket stream endpoint."""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect

from backend.core.auth import authenticate_websocket, authenticated_owner
from backend.core.dependencies import get_runtime
from backend.core.exceptions import BackendError, utc_now
from backend.state.runtime import AppRuntime

router = APIRouter(tags=["simulation"])


@router.post("/api/v1/simulations", status_code=201)
async def create_simulation(
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    runtime.ensure_session_capacity()
    session = await runtime.run_in_worker(runtime.pipeline.simulation, body)
    runtime.store_session(session, owner)
    return await runtime.run_in_worker(session.snapshot)


@router.delete("/api/v1/simulations/{session_id}")
async def delete_simulation(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    runtime.delete_session(session_id, owner)
    return {"deleted": True, "session_id": session_id}


@router.get("/api/v1/simulations/compare")
async def compare_simulations(
    session_id: str = Query(min_length=1),
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).compare)


@router.get("/api/v1/simulations")
async def list_simulations(
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    ids = runtime.list_session_ids(owner)
    return [await runtime.run_in_worker(runtime.get_session(sid, owner).snapshot) for sid in ids]


@router.get("/api/v1/simulations/{session_id}")
async def simulation_snapshot(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).snapshot)


@router.post("/api/v1/simulations/{session_id}/step")
async def simulation_step(
    session_id: str,
    body: dict[str, Any] | None = None,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    result = await runtime.run_in_worker(runtime.get_session(session_id, owner).step, body)
    await runtime.publish_frame(session_id)
    return result


@router.get("/api/v1/simulations/{session_id}/state")
async def simulation_state(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).state)


@router.get("/api/v1/simulations/{session_id}/history")
async def simulation_history(
    session_id: str,
    include_deltas: bool = True,
    from_step: int | None = Query(default=None, ge=0),
    to_step: int | None = Query(default=None, ge=0),
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    history = await runtime.run_in_worker(
        runtime.get_session(session_id, owner).history, include_deltas
    )
    history["points"] = [
        point
        for point in history["points"]
        if (from_step is None or point["step_index"] >= from_step)
        and (to_step is None or point["step_index"] <= to_step)
    ]
    history["total_steps"] = len(history["points"])
    return history


@router.post("/api/v1/simulations/{session_id}/interventions")
async def simulation_intervention(
    session_id: str,
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    result = await runtime.run_in_worker(runtime.get_session(session_id, owner).intervene, body)
    await runtime.publish_frame(session_id)
    return result


@router.get("/api/v1/simulations/{session_id}/resources")
async def simulation_resources(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).inventory)


@router.put("/api/v1/simulations/{session_id}/resources")
async def update_simulation_resources(
    session_id: str,
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    result = await runtime.run_in_worker(
        runtime.get_session(session_id, owner).update_resources, body
    )
    await runtime.publish_frame(session_id)
    return result


@router.get("/api/v1/simulations/{session_id}/agents")
async def simulation_agents(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return (await runtime.run_in_worker(runtime.get_session(session_id, owner).inventory))["agents"]


@router.post("/api/v1/simulations/{session_id}/outages")
async def simulation_outage(
    session_id: str,
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    result = await runtime.run_in_worker(runtime.get_session(session_id, owner).outage, body)
    await runtime.publish_frame(session_id)
    return result


@router.get("/api/v1/simulations/{session_id}/layers")
async def simulation_layers(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).layers)


@router.post("/api/v1/simulations/{session_id}/checkpoints")
async def create_checkpoint(
    session_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.get_session(session_id, owner).checkpoint)


@router.post("/api/v1/simulations/{session_id}/restore")
async def restore_checkpoint(
    session_id: str,
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    result = await runtime.run_in_worker(runtime.get_session(session_id, owner).restore, body)
    await runtime.publish_frame(session_id)
    return result


@router.delete("/api/v1/simulations/{session_id}/checkpoints/{checkpoint_id}")
async def discard_checkpoint(
    session_id: str,
    checkpoint_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(
        runtime.get_session(session_id, owner).discard, {"checkpoint_id": checkpoint_id}
    )


@router.post("/api/v1/simulations/{session_id}/{action}")
async def simulation_transition(
    session_id: str,
    action: Literal["start", "pause", "resume", "reset", "stop"],
    body: dict[str, Any] | None = None,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    transition = {"action": action} if body is None else body
    if transition.get("action") != action:
        raise BackendError(422, "INVALID_INPUT", "Transition body must match the action path.", "action")
    result = await runtime.run_in_worker(
        runtime.get_session(session_id, owner).transition, transition
    )
    await runtime.publish_frame(session_id)
    return result


@router.websocket("/api/v1/ws/simulations/{session_id}")
async def simulation_socket(
    websocket: WebSocket,
    session_id: str,
    playback_speed: float = Query(default=1.0, ge=0.25, le=60),
    last_seq: int = Query(default=0, ge=0),
    update_mode: Literal["delta", "full"] = "delta",
):
    owner = authenticate_websocket(websocket)
    if owner is None:
        await websocket.close(code=4401)
        return
    runtime: AppRuntime = websocket.app.state.runtime
    try:
        session = runtime.get_session(session_id, owner)
    except BackendError:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    runtime.register_socket(session_id, websocket)
    try:
        snap = await runtime.run_in_worker(session.snapshot)
        latest_seq = snap["latest_seq"]
        force_full = update_mode == "full" or last_seq == 0 or last_seq != latest_seq
        frame = await runtime.run_in_worker(session.frame, force_full)
        frame["playback_speed"] = playback_speed
        await websocket.send_json(frame)
        while True:
            try:
                message = await websocket.receive_json()
            except (ValueError, json.JSONDecodeError):
                await websocket.send_json(
                    {
                        "event_type": "error",
                        "error": {"code": "INVALID_JSON", "message": "Expected a valid JSON object."},
                    }
                )
                continue
            if not isinstance(message, dict):
                await websocket.send_json(
                    {
                        "event_type": "error",
                        "error": {"code": "INVALID_COMMAND", "message": "Expected a JSON object."},
                    }
                )
                continue
            command = message.get("type")
            if command == "ping":
                await websocket.send_json(
                    {
                        "event_type": "heartbeat",
                        "session_id": session_id,
                        "server_time_utc": utc_now(),
                    }
                )
            elif command in ("request_snapshot", "resume_from_seq"):
                frame = await runtime.run_in_worker(session.frame, True)
                frame["playback_speed"] = playback_speed
                await websocket.send_json(frame)
            elif command == "set_playback_speed":
                speed = message.get("playback_speed")
                if (
                    not isinstance(speed, (int, float))
                    or isinstance(speed, bool)
                    or not 0.25 <= speed <= 60
                ):
                    await websocket.send_json(
                        {"event_type": "error", "error": {"code": "INVALID_PLAYBACK_SPEED"}}
                    )
                    continue
                playback_speed = float(speed)
                frame = await runtime.run_in_worker(session.frame, True)
                frame["playback_speed"] = playback_speed
                await websocket.send_json(frame)
            elif command in ("pause", "resume", "stop", "reset"):
                try:
                    await runtime.run_in_worker(session.transition, {"action": command})
                except Exception as exc:
                    body = getattr(exc, "body", None) or {
                        "code": "TRANSITION_FAILED",
                        "message": "Lifecycle transition rejected.",
                    }
                    err_obj = body["error"] if isinstance(body, dict) and "error" in body else body
                    await websocket.send_json({"event_type": "error", "error": err_obj})
                    continue
                await runtime.publish_frame(session_id)
            else:
                await websocket.send_json(
                    {"event_type": "error", "error": {"code": "UNKNOWN_COMMAND"}}
                )
    except WebSocketDisconnect:
        pass
    finally:
        runtime.unregister_socket(session_id, websocket)
