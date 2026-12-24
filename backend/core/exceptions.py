"""Shared API exception envelope and FastAPI exception handlers."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from backend.core.config import CONTRACT_VERSION

logger = logging.getLogger("fireline.backend")


def utc_now() -> str:
    """Return current UTC timestamp formatted with trailing Z."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class BackendError(Exception):
    """Domain or transport error serialized using the standard FIRELINE error envelope."""

    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = {
            "error": {"code": code, "message": message, "field": field, "details": {}},
            "request_id": "req-" + uuid4().hex,
            "timestamp_utc": utc_now(),
            "contract_version": CONTRACT_VERSION,
        }


def error_response(
    status: int,
    code: str,
    message: str,
    request_id: str,
    field: str | None = None,
) -> JSONResponse:
    """Build a JSONResponse adhering to the canonical FIRELINE error schema."""
    return JSONResponse(
        status_code=status,
        content={
            "error": {"code": code, "message": message, "field": field, "details": {}},
            "request_id": request_id,
            "timestamp_utc": utc_now(),
            "contract_version": CONTRACT_VERSION,
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register canonical exception handlers for BackendError, HTTP, Pydantic, and unexpected errors."""

    @app.exception_handler(BackendError)
    async def backend_error_handler(request: Request, exc: BackendError):
        body = dict(exc.body)
        body["request_id"] = getattr(request.state, "request_id", None) or body.get("request_id")
        return JSONResponse(status_code=exc.status, content=body)

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        code = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return error_response(
            exc.status_code,
            code,
            str(exc.detail),
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
        )

    @app.exception_handler(ValidationError)
    async def pydantic_error_handler(request: Request, exc: ValidationError):
        first = exc.errors(include_url=False, include_input=False)[0]
        field = ".".join(str(item) for item in first["loc"]) or None
        return error_response(
            422,
            "INVALID_INPUT",
            first["msg"],
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
            field,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        status = getattr(exc, "status", None)
        body = getattr(exc, "body", None)
        if isinstance(status, int) and isinstance(body, dict) and "error" in body:
            body = dict(body)
            body["request_id"] = getattr(request.state, "request_id", None) or body.get("request_id")
            return JSONResponse(status_code=status, content=body)
        logger.exception("Unhandled request failure", exc_info=exc)
        return error_response(
            500,
            "INTERNAL_ERROR",
            "Processing failed. Inspect server logs using the request ID.",
            getattr(request.state, "request_id", None) or "req-" + uuid4().hex,
        )
