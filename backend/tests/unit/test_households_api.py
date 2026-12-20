"""Handler tests for POST /households, GET /households/{id}, and GET /tonight/{id} (L5)."""

from __future__ import annotations

import io
import json
from datetime import date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.households import hash_household_ref
from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import IST, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-l5"


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class _FakeWeather:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon)
        self.calls += 1
        if self.fail:
            raise UpstreamUnavailable("Open-Meteo down")
        start, _ = night_window(anchor_date)
        points = tuple(
            HourlyPoint(
                time=start + timedelta(hours=i),
                temp_2m_c=3.2,
                dew_point_c=-0.5,
                cloud_cover_pct=0.0,
                wind_ms=0.5,
            )
            for i in range(9)
        )
        return WeatherResult(points=points, source="live", fetched_at=start - timedelta(hours=6))


def _event(
    method: str,
    path: str,
    body: str | None = None,
    *,
    request_id: str = "req-l5",
) -> dict[str, Any]:
    ev: dict[str, Any] = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": "application/json", "accept": "application/json"},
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
            "routeKey": "$default",
            "stage": "$default",
            "time": "20/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797760800000,
        },
        "isBase64Encoded": False,
    }
    if body is not None:
        ev["body"] = body
    return ev


def _valid_payload(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "first_name": "रमेश",
        "language": "hi-IN",
        "lat": 28.3049,
        "lon": 74.9612,
        "crops": ["sensitive"],
        "animals": ["calf"],
        "heater_type": "charcoal",
        "field_position": "low_lying",
    }
    base.update(overrides)
    return base


def _setup(*, fail_weather: bool = False) -> tuple[MemoryStore, _FakeWeather, _FakeClock]:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    store = MemoryStore()
    weather = _FakeWeather(fail=fail_weather)
    clock = _FakeClock(now)
    api.configure_dependencies(store=store, weather_live=weather, clock=clock)
    return store, weather, clock


def test_create_get_and_tonight_happy_path_and_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, weather, clock = _setup()
    log_buf = io.StringIO()
    handler_obj = api.logger.registered_handler
    monkeypatch.setattr(handler_obj, "stream", log_buf)
    res_create = api.handler(
        _event("POST", "/households", json.dumps(_valid_payload()), request_id="req-c"),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res_create["statusCode"] == 201
    hh_id = json.loads(res_create["body"])["household_id"]

    res_get = api.handler(
        _event("GET", f"/households/{hh_id}", request_id="req-g"),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res_get["statusCode"] == 200
    prof = json.loads(res_get["body"])
    assert prof["lat_rounded"] == 28.3
    assert prof["lon_rounded"] == 74.96

    res_tonight_1 = api.handler(
        _event("GET", f"/tonight/{hh_id}", request_id="req-t1"),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res_tonight_1["statusCode"] == 200
    body1 = json.loads(res_tonight_1["body"])
    assert body1["data_source"] == "live"
    assert body1["assessment"]["level"] == "HIGH"
    assert body1["advice"]["text_hi"]
    assert body1["advice"]["text_en"]
    assert weather.calls == 1

    # Second call within 12 h serves from cache with visible warning
    clock.current = clock.current + timedelta(hours=1)
    res_tonight_2 = api.handler(
        _event("GET", f"/tonight/{hh_id}", request_id="req-t2"),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res_tonight_2["statusCode"] == 200
    body2 = json.loads(res_tonight_2["body"])
    assert body2["data_source"] == "cache"
    assert body2["warnings"]
    assert weather.calls == 1

    # Privacy check (E20): no PII name, full coords, or raw household id in logs
    log_text = log_buf.getvalue()
    assert "रमेश" not in log_text
    assert "28.3049" not in log_text
    assert "74.9612" not in log_text
    assert hh_id not in log_text
    assert hash_household_ref(hh_id) in log_text
    assert "req-t1" in log_text

    # TTL lag check: physically present but expired -> 404
    store.force_expire(f"HH#{hh_id}", "PROFILE", ttl=int(clock.current.timestamp()) - 1)
    res_expired = api.handler(_event("GET", f"/households/{hh_id}"), _DummyContext())  # type: ignore[arg-type]
    assert res_expired["statusCode"] == 404


@pytest.mark.parametrize(
    "raw_body",
    [
        "",
        "{bad json",
        "[]",
        json.dumps(_valid_payload(extra_field="nope")),
        json.dumps(_valid_payload(lat=40.0)),  # outside India bbox (E8)
        json.dumps(_valid_payload(lon=60.0)),
        json.dumps(_valid_payload(lat="not-a-number")),
        json.dumps(_valid_payload(first_name="")),
        json.dumps(_valid_payload(first_name="a" * 41)),
        json.dumps(_valid_payload(first_name="<script>alert(1)</script>")),
        json.dumps(_valid_payload(first_name="Ramesh 🌱")),
        json.dumps(_valid_payload(first_name="\x00\x07")),
        json.dumps(_valid_payload(crops=["sensitive"] * 6)),
        json.dumps(_valid_payload(group="INVALID SPACE")),
        json.dumps(_valid_payload(first_name="Ramesh")) + (" " * 270_000),  # > 256 KB
    ],
)
def test_create_household_rejects_invalid_payloads_with_400(raw_body: str) -> None:
    _setup()
    res = api.handler(
        _event("POST", "/households", raw_body, request_id="req-bad"), _DummyContext()
    )  # type: ignore[arg-type]
    assert res["statusCode"] == 400
    body = json.loads(res["body"])
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "invalid_input"
    assert body["error"]["request_id"] == "req-bad"


def test_get_household_and_tonight_malformed_and_unknown_ids() -> None:
    _setup()
    res_bad = api.handler(
        _event("GET", "/households/not-a-uuid", request_id="r-bad"), _DummyContext()
    )  # type: ignore[arg-type]
    assert res_bad["statusCode"] == 400
    assert json.loads(res_bad["body"])["error"]["code"] == "invalid_input"

    missing_id = str(uuid4())
    res_404 = api.handler(_event("GET", f"/households/{missing_id}"), _DummyContext())  # type: ignore[arg-type]
    assert res_404["statusCode"] == 404
    assert json.loads(res_404["body"])["error"]["code"] == "not_found"

    res_t_bad = api.handler(_event("GET", "/tonight/bad-id"), _DummyContext())  # type: ignore[arg-type]
    assert res_t_bad["statusCode"] == 400

    res_t_404 = api.handler(_event("GET", f"/tonight/{missing_id}"), _DummyContext())  # type: ignore[arg-type]
    assert res_t_404["statusCode"] == 404


def test_tonight_weather_down_returns_200_insufficient_data() -> None:
    _setup(fail_weather=True)
    res_create = api.handler(
        _event("POST", "/households", json.dumps(_valid_payload())),
        _DummyContext(),  # type: ignore[arg-type]
    )
    hh_id = json.loads(res_create["body"])["household_id"]
    res = api.handler(_event("GET", f"/tonight/{hh_id}"), _DummyContext())  # type: ignore[arg-type]
    assert res["statusCode"] == 200
    body = json.loads(res["body"])
    assert body["assessment"]["level"] == "INSUFFICIENT_DATA"
    assert body["advice"]["actions"] == []
    assert body["warnings"]


def test_wrong_method_on_new_routes_returns_405() -> None:
    _setup()
    res_hh = api.handler(_event("GET", "/households"), _DummyContext())  # type: ignore[arg-type]
    assert res_hh["statusCode"] == 405
    assert res_hh["headers"]["Allow"] == "POST"

    res_one = api.handler(_event("POST", f"/households/{uuid4()}"), _DummyContext())  # type: ignore[arg-type]
    assert res_one["statusCode"] == 405
    assert res_one["headers"]["Allow"] == "GET"

    res_tonight = api.handler(_event("DELETE", f"/tonight/{uuid4()}"), _DummyContext())  # type: ignore[arg-type]
    assert res_tonight["statusCode"] == 405
    assert res_tonight["headers"]["Allow"] == "GET"


def test_options_preflight_on_known_route_returns_204() -> None:
    _setup()
    res_opt = api.handler(_event("OPTIONS", "/households"), _DummyContext())  # type: ignore[arg-type]
    assert res_opt["statusCode"] == 204
