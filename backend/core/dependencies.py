"""FastAPI dependency helpers for accessing app-scoped runtime state and configuration."""

from __future__ import annotations

from typing import Any

from fastapi import Request

from backend.core.config import BackendSettings
from backend.state.runtime import AppRuntime


def get_runtime(request: Request) -> AppRuntime:
    """Resolve the application-scoped runtime container."""
    return request.app.state.runtime


def get_settings(request: Request) -> BackendSettings:
    """Resolve immutable backend configuration for the active app instance."""
    return request.app.state.runtime.settings


def get_pipeline(request: Request) -> Any:
    """Resolve the loaded FIRELINE integration pipeline."""
    return request.app.state.pipeline
