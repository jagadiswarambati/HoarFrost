"""Thin HTTP API Lambda handler (Layer 0: GET /health only)."""

from __future__ import annotations

from typing import Any

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response, content_types
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import BaseModel, ConfigDict

from hoarfrost import __version__

logger = Logger(service="hoarfrost")
app = APIGatewayHttpResolver(enable_validation=True)


class HealthResponse(BaseModel):
    """Liveness response payload for GET /health."""

    model_config = ConfigDict(frozen=True)

    status: str
    version: str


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


def _error_response(status_code: int, code: str, message: str) -> Response[dict[str, Any]]:
    """Build a RULES.md section 8 error-model JSON response."""
    return Response(
        status_code=status_code,
        content_type=content_types.APPLICATION_JSON,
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
    """Return the standard error model for unknown routes or methods."""
    _ = exc
    return _error_response(404, "not_found", "The requested resource was not found.")


@app.exception_handler(Exception)  # type: ignore[untyped-decorator]
def handle_unexpected_error(exc: Exception) -> Response[dict[str, Any]]:
    """Catch unexpected errors without exposing internal details."""
    logger.exception("Unhandled exception in API handler", extra={"exc_type": type(exc).__name__})
    return _error_response(500, "internal", "An unexpected error occurred.")


@app.get("/health")
def health() -> HealthResponse:
    """Return service liveness and version."""
    return HealthResponse(status="ok", version=__version__)


def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """AWS Lambda entrypoint for API Gateway HTTP API v2 events."""
    return app.resolve(event, context)
