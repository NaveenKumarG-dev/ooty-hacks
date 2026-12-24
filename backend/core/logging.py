"""Structured request-ID middleware and backend logging helper."""

from __future__ import annotations

import logging
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.core.exceptions import error_response

REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,128}")


def get_logger(name: str = "fireline.backend") -> logging.Logger:
    """Return a consistently named logger for backend modules."""
    return logging.getLogger(name)


def resolve_request_id(received: str) -> str:
    """Reuse caller-supplied request ID when safe, otherwise generate a new UUID hex ID."""
    if received and REQUEST_ID_PATTERN.fullmatch(received):
        return received
    return "req-" + uuid4().hex


def install_request_context_middleware(app: FastAPI) -> None:
    """Attach X-Request-ID propagation and unhandled-exception envelope handling."""
    logger = get_logger()

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = resolve_request_id(request.headers.get("X-Request-ID", ""))
        request.state.request_id = request_id
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            status = getattr(exc, "status", None)
            body = getattr(exc, "body", None)
            if isinstance(status, int) and isinstance(body, dict) and "error" in body:
                body = dict(body)
                body["request_id"] = request_id
                response = JSONResponse(status_code=status, content=body)
                response.headers["X-Request-ID"] = request_id
                return response
            logger.exception("Unhandled request failure", extra={"request_id": request_id})
            response = error_response(500, "INTERNAL_ERROR", "Processing failed.", request_id)
            response.headers["X-Request-ID"] = request_id
            return response
