"""Shared HTTP and WebSocket authentication helpers."""

from __future__ import annotations

import hmac

from fastapi import Depends, HTTPException, Request, WebSocket
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
bearer = HTTPBearer(auto_error=False)


def is_local_peer(client_host: str | None) -> bool:
    """Return True when the peer originates from a loopback or testclient host."""
    return client_host is not None and client_host in LOCAL_HOSTS


async def authenticated_owner(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    """Resolve authenticated owner identity for HTTP routes."""
    expected = request.app.state.api_token
    if expected:
        supplied = (
            credentials.credentials
            if credentials and credentials.scheme.lower() == "bearer"
            else request.cookies.get("fireline_token", "")
        )
        if hmac.compare_digest(supplied, expected):
            return "operator"
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")
    if is_local_peer(request.client.host if request.client is not None else None):
        return "local"
    raise HTTPException(status_code=503, detail="Configure FIRELINE_API_TOKEN before remote access.")


def authenticate_websocket(websocket: WebSocket) -> str | None:
    """Authenticate a WebSocket upgrade request and return owner string, or None if denied."""
    expected = websocket.app.state.api_token
    authorization = websocket.headers.get("authorization", "")
    supplied = (
        authorization[7:]
        if authorization.lower().startswith("bearer ")
        else websocket.cookies.get("fireline_token", "")
    )
    local = is_local_peer(websocket.client.host if websocket.client is not None else None)
    if (expected and not hmac.compare_digest(supplied, expected)) or (not expected and not local):
        return None
    return "operator" if expected else "local"
