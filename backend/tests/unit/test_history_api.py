"""Unit and handler tests for GET /households/{id}/history (F3, FR-10, E53-E57)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from aws_lambda_powertools.utilities.typing import LambdaContext
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.history import (
    HISTORY_DEGRADED_NOTE,
    HISTORY_HONESTY_NOTE,
    HISTORY_STORED_ONLY_NOTE,
    build_history_response,
    history_anchor_dates,
    parse_history_days,
)
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint
from hoarfrost.domain.timeutil import IST, night_anchor_date, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult


class _FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class _FakeLambdaContext(LambdaContext):
    _function_name = "hoarfrost-test"
    _memory_limit_in_mb = 512
    _invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:test"
    _aws_request_id = "ctx-req-history"


def _make_event(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    query: dict[str, str] | None = None,
    req_id: str = "req-hist-1",
) -> dict[str, Any]:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "queryStringParameters": query,
        "headers": {"content-type": "application/json"},
        "requestContext": {
            "requestId": req_id,
            "stage": "$default",
            "http": {"method": method, "path": path},
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def _night_points(
    anchor: date,
    *,
    temp_2m: float = 2.0,
    cloud: float = 0.0,
    wind: float = 0.5,
) -> tuple[HourlyPoint, ...]:
    start, _ = night_window(anchor)
    return tuple(
        HourlyPoint(
            time=start + timedelta(hours=h),
            temp_2m_c=temp_2m,
            dew_point_c=-1.0,
            cloud_cover_pct=cloud,
            wind_ms=wind,
            soil_temp_c=None,
        )
        for h in range(9)
    )


class _BulkWeatherFake:
    def __init__(
        self,
        points: tuple[HourlyPoint, ...] = (),
        *,
        fail: bool = False,
        fetched_at: datetime | None = None,
    ) -> None:
        self._points = points
        self._fail = fail
        self._fetched_at = fetched_at or datetime(2026, 12, 20, 16, 0, tzinfo=IST)
        self.calls = 0

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon, anchor_date)
        self.calls += 1
        if self._fail:
            raise UpstreamUnavailable("weather down")
        return WeatherResult(points=self._points, source="live", fetched_at=self._fetched_at)

    def fetch_past_hourly(self, lat: float, lon: float, *, past_days: int) -> WeatherResult:
        _ = (lat, lon, past_days)
        self.calls += 1
        if self._fail:
            raise UpstreamUnavailable("past weather down")
        return WeatherResult(points=self._points, source="live", fetched_at=self._fetched_at)


def _create_hh(store: MemoryStore, clock: _FixedClock) -> str:
    api.configure_dependencies(store=store, clock=clock)
    ev = _make_event(
        "POST",
        "/households",
        body={
            "first_name": "Ramesh",
            "language": "hi-IN",
            "lat": 28.3,
            "lon": 74.96,
            "crops": ["sensitive"],
            "animals": ["calf"],
            "heater_type": "charcoal",
            "field_position": "low_lying",
        },
    )
    resp = api.handler(ev, _FakeLambdaContext())
    assert resp["statusCode"] == 201
    return str(json.loads(resp["body"])["household_id"])


def test_parse_history_days_bounds_e55() -> None:
    assert parse_history_days(None) == 14
    assert parse_history_days("1") == 1
    assert parse_history_days("30") == 30
    assert parse_history_days(" 7 ") == 7

    for bad in ("", "0", "-1", "31", "99", "abc", "14.5", "1e2"):
        try:
            parse_history_days(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for {bad!r}")


def test_build_history_response_stored_vs_recomputed_and_determinism() -> None:
    config = load_thresholds()
    anchors = history_anchor_dates(date(2026, 12, 20), 4)
    stored = {
        anchors[-1]: {
            "assessment": {
                "level": "HIGH",
                "t_ground_c": -1.5,
                "t_2m_c": 2.0,
                "threshold_c": 1.0,
                "inputs": [{"temp_2m_c": 2.0}],
            }
        }
    }
    weather = {
        anchors[0]: _night_points(anchors[0], temp_2m=12.0, cloud=90.0, wind=5.0),
        anchors[1]: _night_points(anchors[1], temp_2m=4.0, cloud=10.0, wind=1.0),
        anchors[2]: _night_points(anchors[2], temp_2m=1.5, cloud=0.0, wind=0.5),
    }
    actions = {
        anchors[2]: [
            {"action_id": "a1", "status": "done"},
            {"action_id": "a2", "status": "pending"},
        ],
        anchors[3]: [
            {"action_id": "a1", "status": "done"},
            {"action_id": "a2", "status": "done"},
        ],
    }
    r1 = build_history_response(
        anchor_dates=anchors,
        stored_assessments=stored,
        weather_by_date=weather,
        actions_by_date=actions,
        crops=(CropClass.SENSITIVE,),
        field_position=FieldPosition.LOW_LYING,
        config=config,
    )
    r2 = build_history_response(
        anchor_dates=anchors,
        stored_assessments=stored,
        weather_by_date=weather,
        actions_by_date=actions,
        crops=(CropClass.SENSITIVE,),
        field_position=FieldPosition.LOW_LYING,
        config=config,
    )
    assert r1 == r2
    assert [n.data_source for n in r1.nights] == [
        "recomputed",
        "recomputed",
        "recomputed",
        "stored",
    ]
    assert r1.summary.adherence_pct == 75.0
    assert r1.summary.coldest_night == anchors[2].isoformat()
    assert r1.summary.nights_at_risk >= 2
    assert r1.note == HISTORY_HONESTY_NOTE


def test_history_route_mix_caching_and_no_assessment_write() -> None:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    clock = _FixedClock(now)
    store = MemoryStore()
    hh_id = _create_hh(store, clock)
    today = night_anchor_date(now)
    anchors = history_anchor_dates(today, 3)

    # Seed one stored assessment for today with a distinctive value (E56).
    store.put_assessment(
        hh_id,
        today,
        "tonight",
        {
            "assessment": {
                "level": "WATCH",
                "t_ground_c": 1.8,
                "t_2m_c": 4.2,
                "threshold_c": 1.0,
                "inputs": [{"temp_2m_c": 4.2}],
            }
        },
        ttl=int((now + timedelta(days=7)).timestamp()),
    )
    store.put_action(
        hh_id,
        today,
        "cover_crops",
        {"action_id": "cover_crops", "status": "done", "rank": 1},
        ttl=int((now + timedelta(days=7)).timestamp()),
    )

    bulk_points = _night_points(anchors[0], temp_2m=1.0) + _night_points(anchors[1], temp_2m=14.0)
    weather = _BulkWeatherFake(bulk_points, fetched_at=now)
    api.configure_dependencies(store=store, weather_live=weather, clock=clock)

    resp1 = api.handler(
        _make_event("GET", f"/households/{hh_id}/history", query={"days": "3"}),
        _FakeLambdaContext(),
    )
    assert resp1["statusCode"] == 200
    body1 = json.loads(resp1["body"])
    assert len(body1["nights"]) == 3
    assert [n["data_source"] for n in body1["nights"]] == ["recomputed", "recomputed", "stored"]
    assert body1["nights"][-1]["level"] == "WATCH"
    assert body1["nights"][-1]["ground_temp_c"] == 1.8
    assert body1["summary"]["adherence_pct"] == 100.0
    assert weather.calls == 1

    # Recomputed nights MUST NEVER be stored as live assessments.
    assert store.get_assessment(hh_id, anchors[0], "tonight", now=now) is None
    assert store.get_assessment(hh_id, anchors[1], "tonight", now=now) is None

    # Repeat request must hit forecast cache (zero additional upstream weather calls).
    resp2 = api.handler(
        _make_event("GET", f"/households/{hh_id}/history", query={"days": "3"}),
        _FakeLambdaContext(),
    )
    assert resp2["statusCode"] == 200
    assert weather.calls == 1
    assert json.loads(resp2["body"]) == body1


def test_history_route_weather_failure_e54_and_empty_new_hh_e57() -> None:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    clock = _FixedClock(now)
    store = MemoryStore()
    hh_id = _create_hh(store, clock)
    weather = _BulkWeatherFake(fail=True)
    api.configure_dependencies(store=store, weather_live=weather, clock=clock)

    # New household with no stored assessments and weather down (E54 + E57).
    resp_empty = api.handler(
        _make_event("GET", f"/households/{hh_id}/history"),
        _FakeLambdaContext(),
    )
    assert resp_empty["statusCode"] == 200
    body_empty = json.loads(resp_empty["body"])
    assert body_empty["nights"] == []
    assert body_empty["summary"]["adherence_pct"] is None
    assert body_empty["summary"]["coldest_night"] is None
    assert body_empty["summary"]["nights_at_risk"] == 0
    assert body_empty["note"] == HISTORY_STORED_ONLY_NOTE

    # Add one stored assessment; with weather down return stored only with degraded note.
    today = night_anchor_date(now)
    store.put_assessment(
        hh_id,
        today,
        "tonight",
        {
            "assessment": {
                "level": "HIGH",
                "t_ground_c": -0.4,
                "t_2m_c": 2.0,
                "threshold_c": 1.0,
                "inputs": [{"temp_2m_c": 2.0}],
            }
        },
        ttl=int((now + timedelta(days=7)).timestamp()),
    )
    resp_stored = api.handler(
        _make_event("GET", f"/households/{hh_id}/history", query={"days": "5"}),
        _FakeLambdaContext(),
    )
    assert resp_stored["statusCode"] == 200
    body_stored = json.loads(resp_stored["body"])
    assert len(body_stored["nights"]) == 1
    assert body_stored["nights"][0]["data_source"] == "stored"
    assert body_stored["note"] == HISTORY_DEGRADED_NOTE or body_stored["note"] == (
        HISTORY_STORED_ONLY_NOTE
    )


def test_history_route_days_validation_and_expired_household() -> None:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    clock = _FixedClock(now)
    store = MemoryStore()
    hh_id = _create_hh(store, clock)
    api.configure_dependencies(store=store, weather_live=_BulkWeatherFake(), clock=clock)

    for bad_days in ("0", "99", "-3", "abc"):
        resp = api.handler(
            _make_event("GET", f"/households/{hh_id}/history", query={"days": bad_days}),
            _FakeLambdaContext(),
        )
        assert resp["statusCode"] == 400
        assert json.loads(resp["body"])["error"]["code"] == "invalid_input"

    # Malformed UUID -> 400
    resp_bad_id = api.handler(
        _make_event("GET", "/households/not-a-uuid/history"),
        _FakeLambdaContext(),
    )
    assert resp_bad_id["statusCode"] == 400

    # Expired household -> 404 (TTL deletion lag respected)
    store.force_expire(f"HH#{hh_id}", "PROFILE", ttl=int(now.timestamp()) - 10)
    resp_expired = api.handler(
        _make_event("GET", f"/households/{hh_id}/history"),
        _FakeLambdaContext(),
    )
    assert resp_expired["statusCode"] == 404
    assert json.loads(resp_expired["body"])["error"]["code"] == "not_found"


def test_open_meteo_fetch_past_hourly_params_and_clamping() -> None:
    from hoarfrost.adapters.open_meteo import OpenMeteoProvider

    captured_urls: list[str] = []

    def fake_get(url: str, timeout: float) -> tuple[int, str]:
        _ = timeout
        captured_urls.append(url)
        payload = {
            "hourly_units": {"wind_speed_10m": "m/s"},
            "hourly": {
                "time": ["2026-12-19T22:00"],
                "temperature_2m": [5.0],
                "dew_point_2m": [1.0],
                "cloud_cover": [20.0],
                "wind_speed_10m": [1.5],
                "soil_temperature_0cm": [4.0],
            },
        }
        return 200, json.dumps(payload)

    provider = OpenMeteoProvider(
        clock=_FixedClock(datetime(2026, 12, 20, 16, 0, tzinfo=IST)),
        http_get=fake_get,
    )
    res = provider.fetch_past_hourly(28.304, 74.961, past_days=15)
    assert len(res.points) == 1
    url = captured_urls[0]
    assert "past_days=15" in url
    assert "forecast_days=1" in url
    assert "wind_speed_unit=ms" in url
    assert "timezone=Asia%2FKolkata" in url
    assert "latitude=28.3" in url
    assert "longitude=74.96" in url

    provider.fetch_past_hourly(28.3, 74.96, past_days=500)
    assert "past_days=92" in captured_urls[1]
