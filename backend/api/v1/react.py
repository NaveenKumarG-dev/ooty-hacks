"""Legacy pipeline REACT spread forecasting routes."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends

from backend.core.auth import authenticated_owner
from backend.core.dependencies import get_runtime
from backend.core.exceptions import BackendError
from backend.state.runtime import AppRuntime

router = APIRouter(prefix="/api/v1/react", tags=["react"])


@router.post("/forecast")
async def forecast(
    body: dict[str, Any],
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    return await runtime.run_in_worker(runtime.pipeline.forecast, body)


@router.get("/forecasts/{scenario_id}")
async def cached_forecast(
    scenario_id: str,
    source: Literal["mock", "model_generated"] = "model_generated",
    owner: str = Depends(authenticated_owner),
    runtime: AppRuntime = Depends(get_runtime),
):
    if source == "mock":
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", scenario_id)
            or "2024" in scenario_id
            or "holdout" in scenario_id.lower()
        ):
            raise BackendError(403, "LOCKED_HOLDOUT", "Locked scenario.", "scenario_id")
        fixture = runtime.settings.repo_root / "integration/mocks/scenarios" / scenario_id / "react.json"
        if not fixture.is_file():
            raise BackendError(404, "NOT_FOUND", "No mock forecast is available.", "scenario_id")
        with fixture.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    body = {"scenario_id": scenario_id}
    key = ("phase52_v4", source, json.dumps(body, sort_keys=True))
    cached = runtime.get_cached_forecast(key)
    if cached is not None:
        return cached
    result = await runtime.run_in_worker(runtime.pipeline.forecast, body)
    runtime.set_cached_forecast(key, result)
    return result
