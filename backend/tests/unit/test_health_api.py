"""Baseline tests for GET /health, error envelope (E14), and OpenAPI spec sync."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hoarfrost import __version__
from hoarfrost.handlers.api import app, handler

REPO_ROOT = Path(__file__).resolve().parents[3]
OPENAPI_PATH = REPO_ROOT / "docs" / "openapi.json"


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-123"


def _http_v2_event(method: str, path: str, request_id: str = "req-123") -> dict[str, Any]:
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"accept": "application/json"},
        "requestContext": {
            "accountId": "000000000000",
            "apiId": "test-api",
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
            "requestId": request_id,
            "routeKey": f"{method} {path}",
            "stage": "$default",
            "time": "20/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797760800000,
        },
        "isBase64Encoded": False,
    }


def test_health_returns_ok_and_version() -> None:
    response = handler(_http_v2_event("GET", "/health"), _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body == {"status": "ok", "version": __version__}


def test_unknown_route_returns_error_model() -> None:
    response = handler(_http_v2_event("GET", "/does-not-exist", "req-404"), _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 404
    body = json.loads(response["body"])
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"] == "req-404"
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_wrong_method_returns_error_model() -> None:
    response = handler(_http_v2_event("POST", "/health", "req-405"), _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] in (404, 405)
    body = json.loads(response["body"])
    assert set(body.keys()) == {"error"}
    assert body["error"]["request_id"] == "req-405"


def test_openapi_spec_exists_and_matches_resolver_routes() -> None:
    assert OPENAPI_PATH.exists(), "docs/openapi.json missing; run make openapi"
    spec = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    generated = json.loads(
        app.get_openapi_json_schema(
            title="Hoarfrost API",
            version=__version__,
            openapi_version="3.1.0",
            description=spec["info"]["description"],
        )
    )
    assert "/health" in spec["paths"]
    assert "get" in spec["paths"]["/health"]
    assert set(spec["paths"].keys()) == set(generated["paths"].keys())
