"""App-scoped runtime state container for sessions, jobs, sockets, and forecast cache."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import WebSocket

from backend.core.config import BackendSettings
from backend.core.exceptions import BackendError, utc_now
from backend.core.logging import get_logger

logger = get_logger("fireline.backend.runtime")


@dataclass
class AppRuntime:
    """Mutable state isolated to a single FastAPI application instance (zero module globals)."""

    settings: BackendSettings
    pipeline: Any
    executor: ThreadPoolExecutor
    state_lock: Lock = field(default_factory=Lock)
    sessions: dict[str, Any] = field(default_factory=dict)
    session_owners: dict[str, str] = field(default_factory=dict)
    jobs: dict[str, dict[str, Any]] = field(default_factory=dict)
    job_owners: dict[str, str] = field(default_factory=dict)
    sockets: dict[str, set[WebSocket]] = field(default_factory=dict)
    forecast_cache: dict[tuple[str, str, str], Any] = field(default_factory=dict)
    forecast_lock: Lock = field(default_factory=Lock)

    async def run_in_worker(self, function: Any, *args: Any, **kwargs: Any) -> Any:
        """Execute a synchronous callable inside the instance-scoped thread pool."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self.executor, partial(function, *args, **kwargs))

    def submit_job(self, function: Any, args: tuple[Any, ...], owner: str) -> dict[str, Any]:
        """Submit a bounded background job owned by `owner` and return initial status."""
        job_id = "job-" + uuid4().hex
        now = utc_now()
        entry: dict[str, Any] = {
            "job_id": job_id,
            "status": "queued",
            "created_at_utc": now,
            "updated_at_utc": now,
            "result": None,
            "error": None,
        }
        job_limit = self.settings.max_jobs
        with self.state_lock:
            if len(self.jobs) >= job_limit:
                finished = [
                    jid
                    for jid, meta in self.jobs.items()
                    if meta["status"] in ("succeeded", "failed")
                ]
                for jid in finished[: max(1, len(self.jobs) - job_limit + 1)]:
                    self.jobs.pop(jid, None)
                    self.job_owners.pop(jid, None)
                if len(self.jobs) >= job_limit:
                    raise BackendError(429, "TOO_MANY_JOBS", "Background job queue is full.")
            self.jobs[job_id] = entry
            self.job_owners[job_id] = owner

        def execute() -> None:
            entry["status"] = "running"
            entry["updated_at_utc"] = utc_now()
            try:
                entry["result"] = function(*args)
                entry["status"] = "succeeded"
            except Exception as exc:
                entry["status"] = "failed"
                entry["error"] = getattr(exc, "body", None) or {
                    "error": {"code": "JOB_FAILED", "message": "Job processing failed."}
                }
                logger.exception("Background job failed", extra={"job_id": job_id})
            finally:
                entry["updated_at_utc"] = utc_now()

        self.executor.submit(execute)
        return {key: value for key, value in entry.items() if key not in ("result", "error")}

    def get_job(self, job_id: str, owner: str) -> dict[str, Any]:
        """Return an owner-scoped background job snapshot."""
        job = self.jobs.get(job_id)
        if job is None or self.job_owners.get(job_id) != owner:
            raise BackendError(404, "NOT_FOUND", "Unknown job.", "job_id")
        return dict(job)

    def ensure_session_capacity(self) -> None:
        """Reject new sessions once the configured active-session limit is reached."""
        with self.state_lock:
            if len(self.sessions) >= self.settings.max_sessions:
                raise BackendError(
                    429,
                    "TOO_MANY_SESSIONS",
                    f"Maximum active simulation sessions ({self.settings.max_sessions}) reached. Delete an old session.",
                )

    def store_session(self, session: Any, owner: str) -> None:
        """Register an active simulation session under `owner`."""
        with self.state_lock:
            self.sessions[session.id] = session
            self.session_owners[session.id] = owner

    def get_session(self, session_id: str, owner: str) -> Any:
        """Return an owner-scoped active simulation session or raise 404."""
        with self.state_lock:
            session = self.sessions.get(session_id)
            if session is None or self.session_owners.get(session_id) != owner:
                raise BackendError(404, "NOT_FOUND", "Unknown simulation session.", "session_id")
            return session

    def delete_session(self, session_id: str, owner: str) -> None:
        """Remove an owner-scoped active simulation session and its sockets."""
        with self.state_lock:
            if session_id not in self.sessions or self.session_owners.get(session_id) != owner:
                raise BackendError(404, "NOT_FOUND", "Unknown simulation session.", "session_id")
            self.sessions.pop(session_id, None)
            self.session_owners.pop(session_id, None)
            self.sockets.pop(session_id, None)

    def list_session_ids(self, owner: str) -> list[str]:
        """Return active session IDs belonging to `owner`."""
        with self.state_lock:
            return [sid for sid, value in self.session_owners.items() if value == owner]

    def register_socket(self, session_id: str, websocket: WebSocket) -> None:
        with self.state_lock:
            self.sockets.setdefault(session_id, set()).add(websocket)

    def unregister_socket(self, session_id: str, websocket: WebSocket) -> None:
        with self.state_lock:
            sock_set = self.sockets.get(session_id)
            if sock_set is not None:
                sock_set.discard(websocket)

    async def publish_frame(self, session_id: str) -> None:
        """Broadcast latest frame to all connected WebSocket clients for `session_id`."""
        with self.state_lock:
            session = self.sessions.get(session_id)
            targets = tuple(self.sockets.get(session_id, ()))
        if session is None or not targets:
            return
        frame = await self.run_in_worker(session.frame)
        dead: list[WebSocket] = []
        for socket in targets:
            try:
                await socket.send_json(frame)
            except Exception:
                dead.append(socket)
        if dead:
            with self.state_lock:
                sock_set = self.sockets.get(session_id)
                if sock_set is not None:
                    for socket in dead:
                        sock_set.discard(socket)

    def get_cached_forecast(self, key: tuple[str, str, str]) -> Any | None:
        with self.forecast_lock:
            return self.forecast_cache.get(key)

    def set_cached_forecast(self, key: tuple[str, str, str], value: Any) -> None:
        with self.forecast_lock:
            self.forecast_cache[key] = value

    def clear(self) -> None:
        """Release in-memory session, job, and WebSocket references during shutdown."""
        with self.state_lock:
            self.sockets.clear()
            self.sessions.clear()
            self.session_owners.clear()
            self.jobs.clear()
            self.job_owners.clear()
