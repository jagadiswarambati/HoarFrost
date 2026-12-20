"""Thin HTTP API Lambda handler (Layer 1: GET /health with region and 404/405 error model)."""

from __future__ import annotations

import os
from typing import Any

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response, content_types
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import BaseModel, ConfigDict

from hoarfrost import __version__

logger = Logger(service="hoarfrost")
app = APIGatewayHttpResolver(enable_validation=True)

# Keep in sync with registered routes (verified by tests against docs/openapi.json).
ALLOWED_METHODS_BY_PATH: dict[str, frozenset[str]] = {
    "/health": frozenset({"GET"}),
}


class HealthResponse(BaseModel):
    """Liveness response payload for GET /health."""

    model_config = ConfigDict(frozen=True)

    status: str
    version: str
    region: str


def _request_id() -> str:
    """Return the current API Gateway request id if available."""
    try:
        event = app.current_event
    except (AttributeError, KeyError):
        return "unknown"
    raw = event.raw_event if event is not None else {}
    req_ctx = raw.get("requestContext") if isinstance(raw, dict) else None
    if isinstance(req_ctx, dict):
        req_id = req_ctx.get("requestId")
        if isinstance(req_id, str) and req_id:
            return req_id
    return "unknown"


def _normalized_path() -> str:
    """Return request path with the HTTP API stage prefix removed."""
    try:
        event = app.current_event
    except (AttributeError, KeyError):
        return ""
    raw = event.raw_event if event is not None else {}
    if not isinstance(raw, dict):
        return ""
    path = raw.get("rawPath") or ""
    req_ctx = raw.get("requestContext") or {}
    stage = req_ctx.get("stage") if isinstance(req_ctx, dict) else None
    if isinstance(stage, str) and stage and stage != "$default":
        prefix = f"/{stage}"
        if path.startswith(prefix + "/"):
            return str(path[len(prefix) :])
        if path == prefix:
            return "/"
    return str(path)


def _error_response(
    status_code: int, code: str, message: str, *, allow: str | None = None
) -> Response[dict[str, Any]]:
    """Build a RULES.md section 8 error-model JSON response."""
    headers: dict[str, str] = {}
    if allow:
        headers["Allow"] = allow
    return Response(
        status_code=status_code,
        content_type=content_types.APPLICATION_JSON,
        headers=headers,
        body={
            "error": {
                "code": code,
                "message": message,
                "request_id": _request_id(),
            }
        },
    )


@app.not_found
def handle_not_found(exc: NotFoundError) -> Response[dict[str, Any]]:
    """Return 405 for known paths with wrong HTTP method, else 404 (E14)."""
    _ = exc
    allowed = ALLOWED_METHODS_BY_PATH.get(_normalized_path())
    if allowed:
        return _error_response(
            405,
            "invalid_input",
            "HTTP method is not allowed for this route.",
            allow=", ".join(sorted(allowed)),
        )
    return _error_response(404, "not_found", "The requested resource was not found.")


@app.exception_handler(Exception)  # type: ignore[untyped-decorator]
def handle_unexpected_error(exc: Exception) -> Response[dict[str, Any]]:
    """Catch unexpected errors without exposing internal details."""
    logger.exception("Unhandled exception in API handler", extra={"exc_type": type(exc).__name__})
    return _error_response(500, "internal", "An unexpected error occurred.")


@app.get("/health")
def health() -> HealthResponse:
    """Return service liveness, version, and AWS region."""
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "unknown"
    return HealthResponse(status="ok", version=__version__, region=region)


def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """AWS Lambda entrypoint for API Gateway HTTP API v2 events."""
    result = app.resolve(event, context)
    req_ctx = event.get("requestContext")
    if isinstance(req_ctx, dict):
        req_id = req_ctx.get("requestId")
        if isinstance(req_id, str) and req_id:
            headers = result.setdefault("headers", {})
            headers.setdefault("x-request-id", req_id)
    return result
