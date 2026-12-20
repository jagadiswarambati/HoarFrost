"""Tests for GET /health, 404/405 error envelope (E14), stage prefix, and OpenAPI sync."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from hoarfrost import __version__
from hoarfrost.handlers.api import ALLOWED_METHODS_BY_PATH, app, handler

REPO_ROOT = Path(__file__).resolve().parents[3]
OPENAPI_PATH = REPO_ROOT / "docs" / "openapi.json"


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-123"


def _http_v2_event(
    method: str,
    path: str,
    request_id: str = "req-123",
    *,
    stage: str = "$default",
    route_key: str | None = None,
) -> dict[str, Any]:
    resolved_key = route_key or f"{method} {path}"
    return {
        "version": "2.0",
        "routeKey": resolved_key,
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
            "routeKey": resolved_key,
            "stage": stage,
            "time": "20/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797760800000,
        },
        "isBase64Encoded": False,
    }


def test_health_returns_ok_version_and_region(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    response = handler(_http_v2_event("GET", "/health", "req-ok"), _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 200
    assert response["headers"]["x-request-id"] == "req-ok"
    body = json.loads(response["body"])
    assert body == {"status": "ok", "version": __version__, "region": "ap-south-1"}


def test_health_strips_named_stage_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    event = _http_v2_event("GET", "/prod/health", "req-stage", stage="prod", route_key="$default")
    response = handler(event, _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["region"] == "ap-south-1"


def test_health_defaults_region_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)
    response = handler(_http_v2_event("GET", "/health"), _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["region"] == "unknown"


def test_unknown_route_returns_404_error_model() -> None:
    event = _http_v2_event(
        "GET", "/prod/__smoke_missing_route__", "req-404", stage="prod", route_key="$default"
    )
    response = handler(event, _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 404
    assert response["headers"]["x-request-id"] == "req-404"
    body = json.loads(response["body"])
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"] == "req-404"
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
def test_wrong_method_returns_405_error_model_and_allow_header(method: str) -> None:
    event = _http_v2_event(
        method, "/prod/health", f"req-405-{method}", stage="prod", route_key="$default"
    )
    response = handler(event, _DummyContext())  # type: ignore[arg-type]
    assert response["statusCode"] == 405
    assert response["headers"]["Allow"] == "GET"
    assert response["headers"]["x-request-id"] == f"req-405-{method}"
    body = json.loads(response["body"])
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "invalid_input"
    assert body["error"]["request_id"] == f"req-405-{method}"


def test_openapi_spec_exists_and_matches_resolver_and_method_map() -> None:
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
    expected_methods = {
        path.replace("{household_id}", "{id}"): frozenset(m.upper() for m in ops)
        for path, ops in spec["paths"].items()
    }
    assert expected_methods == ALLOWED_METHODS_BY_PATH
