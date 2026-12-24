"""Legacy pipeline PREVENT routes (alongside geospatial PREVENT v3 in fireline.prevent_geospatial)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.core.auth import authenticated_owner
from backend.core.dependencies import get_runtime
from backend.state.runtime import AppRuntime

router = APIRouter(prefix="/api/v1/prevent", tags=["prevent"])


@router.post("/analyze")
async def prevent_analyze(
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.prevent, body)


@router.get("/scenarios/{scenario_id}")
async def prevent_scenario(
    scenario_id: str,
    include_factors: bool = True,
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(
        runtime.pipeline.prevent,
        {"scenario_id": scenario_id, "include_factors": include_factors},
    )


@router.post("/ignition-probability")
async def ignition_probability(
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.ignition_probability)


@router.post("/proxy/fire-day")
async def fire_day_proxy(
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.proxy, body)


@router.post("/recorded-start")
async def recorded_start(
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.recorded_start, body)
