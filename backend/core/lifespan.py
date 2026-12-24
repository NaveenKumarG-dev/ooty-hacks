"""Application startup and shutdown lifecycle management."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import json
from typing import Any

from fastapi import FastAPI

from backend.core.config import BackendSettings
from backend.core.logging import get_logger
from backend.state.runtime import AppRuntime

logger = get_logger("fireline.backend.lifespan")


def _load_pipeline(settings: BackendSettings, pipeline_factory: Any) -> Any:
    if not settings.archive_path.is_file():
        logger.error("Model archive not found: %s (set FIRELINE_ARCHIVE)", settings.archive_path)
        raise FileNotFoundError(f"Model archive not found: {settings.archive_path}")
    pipeline = pipeline_factory(archive=settings.archive_path)
    try:
        for path in sorted(settings.inputs_dir.glob("*.json")):
            with path.open("r", encoding="utf-8") as handle:
                pipeline.register(json.load(handle))
    except Exception:
        pipeline.close()
        raise
    return pipeline


def _close_optional_service(app: FastAPI, attr: str) -> None:
    svc = getattr(app.state, attr, None)
    if svc is not None:
        svc.close()
        setattr(app.state, attr, None)


def build_lifespan(settings: BackendSettings, *, pipeline_factory: Any = None):
    """Create the FastAPI lifespan context manager bound to `settings`."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if pipeline_factory is None:
            import torch

            torch.set_num_threads(settings.torch_threads)
            from fireline.integration import Pipeline

            factory = Pipeline
        else:
            factory = pipeline_factory

        executor = ThreadPoolExecutor(
            max_workers=settings.max_workers,
            thread_name_prefix="fireline",
        )
        service = None
        runtime = None
        try:
            loop = asyncio.get_running_loop()
            service = await loop.run_in_executor(executor, _load_pipeline, settings, factory)
            runtime = AppRuntime(settings=settings, pipeline=service, executor=executor)

            # Canonical app-scoped runtime container
            app.state.runtime = runtime
            # Back-compat attributes read by existing fireline/*/api.py routers & tests
            app.state.pipeline = service
            app.state.executor = executor
            app.state.state_lock = runtime.state_lock
            app.state.sessions = runtime.sessions
            app.state.session_owners = runtime.session_owners
            app.state.jobs = runtime.jobs
            app.state.job_owners = runtime.job_owners
            app.state.sockets = runtime.sockets
            app.state.forecast_cache = runtime.forecast_cache
            app.state.forecast_lock = runtime.forecast_lock

            # Additive Phase 10.3: Historical REACT forecasting service reusing single Pipeline.
            from fireline.react_historical.service import HistoricalReactService

            hist_service = HistoricalReactService(
                pipeline=service,
                repo_root=settings.repo_root,
                max_workers=settings.max_workers,
            )
            hist_service.bind_loop(loop)
            app.state.react_historical = hist_service

            # Additive Phase 10.3.5: Satellite-driven REACT detection & forecasting service.
            from fireline.react_satellite.service import SatelliteReactService

            sat_service = SatelliteReactService(
                pipeline=service,
                repo_root=settings.repo_root,
                max_workers=settings.max_workers,
                detection_device=settings.detection_device,
            )
            sat_service.bind_loop(loop)
            app.state.react_satellite = sat_service

            # Additive Phase 10.4: Interactive CONTAIN service wrapping canonical Simulation engine.
            from fireline.contain_interactive.service import InteractiveContainService

            contain_service = InteractiveContainService(
                repo_root=settings.repo_root,
                hist_service=hist_service,
                sat_service=sat_service,
                max_workers=settings.max_workers,
            )
            contain_service.bind_loop(loop)
            app.state.contain_interactive = contain_service

            logger.info(
                "FIRELINE backend initialized",
                extra={"archive": str(settings.archive_path), "max_workers": settings.max_workers},
            )
            yield
        finally:
            _close_optional_service(app, "contain_interactive")
            _close_optional_service(app, "react_satellite")
            _close_optional_service(app, "react_historical")
            if runtime is not None:
                runtime.clear()
            executor.shutdown(wait=True)
            if service is not None:
                service.close()
            logger.info("FIRELINE backend shutdown complete")

    return lifespan
