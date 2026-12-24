"""Lightweight FastAPI composition root for FIRELINE."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.router import register_routers
from backend.core.auth import authenticated_owner
from backend.core.config import CONTRACT_VERSION, ROOT, load_settings
from backend.core.exceptions import BackendError, register_exception_handlers
from backend.core.lifespan import build_lifespan
from backend.core.logging import install_request_context_middleware


def create_app(
    *,
    pipeline_factory: Any = None,
    archive: str | Path | None = None,
    inputs_dir: str | Path | None = None,
    api_token: str | None = None,
    max_workers: int = 2,
    max_sessions: int | None = None,
    max_jobs: int | None = None,
) -> FastAPI:
    """Create and configure a FIRELINE FastAPI application instance."""
    settings = load_settings(
        archive=archive,
        inputs_dir=inputs_dir,
        api_token=api_token,
        max_workers=max_workers,
        max_sessions=max_sessions,
        max_jobs=max_jobs,
    )
    app = FastAPI(
        title="FIRELINE API",
        version=CONTRACT_VERSION,
        lifespan=build_lifespan(settings, pipeline_factory=pipeline_factory),
    )
    app.state.api_token = settings.api_token

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    install_request_context_middleware(app)
    register_exception_handlers(app)
    register_routers(app)
    return app


app = create_app()

__all__ = ["CONTRACT_VERSION", "ROOT", "BackendError", "app", "authenticated_owner", "create_app"]
