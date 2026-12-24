"""Common API error and job/session response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    field: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
    request_id: str
    timestamp_utc: str
    contract_version: str


class JobSummary(BaseModel):
    job_id: str
    status: str
    created_at_utc: str
    updated_at_utc: str


class DeleteSessionResponse(BaseModel):
    deleted: bool
    session_id: str
