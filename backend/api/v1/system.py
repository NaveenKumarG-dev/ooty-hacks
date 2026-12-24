"""System health, capabilities, background jobs, and scenario registry routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from backend.core.auth import authenticated_owner
from backend.core.dependencies import get_runtime
from backend.core.exceptions import error_response
from backend.state.runtime import AppRuntime

router = APIRouter(prefix="/api/v1", tags=["system"])


@router.get("/health")
async def health(request: Request):
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        return error_response(503, "MODEL_UNAVAILABLE", "Pipeline is not initialized.", "health")
    runtime = getattr(request.app.state, "runtime", None)
    if runtime is None:
        return error_response(503, "MODEL_UNAVAILABLE", "Runtime is not initialized.", "health")
    return await runtime.run_in_worker(pipeline.health)


@router.get("/capabilities")
async def capabilities(
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.capabilities)


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return runtime.get_job(job_id, owner)


@router.get("/scenarios")
async def scenarios(
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.scenarios)


@router.get("/scenarios/{scenario_id}/environment")
async def scenario_environment(
    scenario_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.environment, scenario_id)


@router.get("/scenarios/{scenario_id}")
async def scenario_summary(
    scenario_id: str,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.summary, scenario_id)
