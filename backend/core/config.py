"""Centralized backend configuration with environment-variable defaults and test overrides."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_VERSION = "1.1.0"
DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


@dataclass(frozen=True)
class BackendSettings:
    """Immutable runtime settings for a FastAPI application instance."""

    repo_root: Path
    archive_path: Path
    inputs_dir: Path
    api_token: str | None
    max_workers: int
    max_sessions: int
    max_jobs: int
    cors_origins: tuple[str, ...]
    torch_threads: int
    detection_device: str


def _resolve_path(raw: str | Path, base: Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else base / path


def load_settings(
    *,
    archive: str | Path | None = None,
    inputs_dir: str | Path | None = None,
    api_token: str | None = None,
    max_workers: int = 2,
    max_sessions: int | None = None,
    max_jobs: int | None = None,
    repo_root: Path = ROOT,
) -> BackendSettings:
    """Build immutable settings from explicit overrides or environment variables."""
    archive_path = _resolve_path(
        archive or os.getenv("FIRELINE_ARCHIVE", repo_root / "releases/phase52_v4.zip"),
        repo_root,
    )
    scenario_dir = _resolve_path(
        inputs_dir or os.getenv("FIRELINE_INPUTS_DIR", repo_root / "integration/phase6/inputs"),
        repo_root,
    )
    configured_token = api_token if api_token is not None else os.getenv("FIRELINE_API_TOKEN")
    session_limit = max(
        1,
        max_sessions if max_sessions is not None else int(os.getenv("FIRELINE_MAX_SESSIONS", "64")),
    )
    job_limit = max(
        1,
        max_jobs if max_jobs is not None else int(os.getenv("FIRELINE_MAX_JOBS", "128")),
    )
    cors_origins = tuple(
        origin.strip()
        for origin in os.getenv("FIRELINE_CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
        if origin.strip()
    )
    torch_threads = max(1, int(os.getenv("FIRELINE_TORCH_THREADS", "2")))
    detection_device = os.getenv("FIRELINE_DETECTION_DEVICE", "cpu")
    return BackendSettings(
        repo_root=repo_root,
        archive_path=archive_path,
        inputs_dir=scenario_dir,
        api_token=configured_token,
        max_workers=max_workers,
        max_sessions=session_limit,
        max_jobs=job_limit,
        cors_origins=cors_origins,
        torch_threads=torch_threads,
        detection_device=detection_device,
    )
