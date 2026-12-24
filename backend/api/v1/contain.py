"""Legacy pipeline CONTAIN optimization, plan, and diagnostic routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from backend.core.auth import authenticated_owner
from backend.core.dependencies import get_runtime
from backend.core.exceptions import BackendError
from backend.state.runtime import AppRuntime

router = APIRouter(prefix="/api/v1/contain", tags=["contain"])


@router.post("/optimize")
async def optimize_containment(
    body: dict[str, Any],
    async_job: bool = False,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    if async_job:
        job = runtime.submit_job(runtime.pipeline.optimize, (body,), owner)
        return JSONResponse(status_code=202, content=job)
    return await runtime.run_in_worker(runtime.pipeline.optimize, body)


@router.get("/plans/{scenario_id}")
async def containment_plan(
    scenario_id: str,
    session_id: str = Query(min_length=1),
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    session = runtime.get_session(session_id, owner)
    if (await runtime.run_in_worker(session.snapshot))["scenario_id"] != scenario_id:
        raise BackendError(404, "NOT_FOUND", "Session does not belong to this scenario.", "scenario_id")
    return await runtime.run_in_worker(session.contain)


@router.get("/diagnostics/{scenario_id}")
async def containment_diagnostics(
    scenario_id: str,
    session_id: str = Query(min_length=1),
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    session = runtime.get_session(session_id, owner)
    if (await runtime.run_in_worker(session.snapshot))["scenario_id"] != scenario_id:
        raise BackendError(404, "NOT_FOUND", "Session does not belong to this scenario.", "scenario_id")
    return await runtime.run_in_worker(session.diagnostics)
