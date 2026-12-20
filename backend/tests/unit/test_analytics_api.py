"""Unit and handler tests for 12-month analytics aggregation and route (PROMPT_POLISH D1, 3.3)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from aws_lambda_powertools.utilities.typing import LambdaContext
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.adapters.open_meteo import OpenMeteoProvider
from hoarfrost.domain.analytics import (
    ANALYTICS_NOTE,
    ANALYTICS_PARTIAL_NOTE,
    aggregate_analytics,
    compute_period_change_pct,
    group_points_by_ist_anchor,
    month_date_bounds,
    month_keys_ending_at,
    parse_analytics_months,
)
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint
from hoarfrost.domain.timeutil import IST, night_window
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
    _aws_request_id = "ctx-req-analytics"


def _make_event(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    query: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "queryStringParameters": query,
        "headers": {"content-type": "application/json"},
        "requestContext": {
            "requestId": "req-analytics-1",
            "stage": "$default",
            "http": {"method": method, "path": path},
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def _night_points(
    anchor: date,
    *,
    temp_2m: float,
    cloud: float = 0.0,
    wind: float = 0.5,
    hours: int = 9,
) -> list[HourlyPoint]:
    start, _ = night_window(anchor)
    return [
        HourlyPoint(
            time=start + timedelta(hours=h),
            temp_2m_c=temp_2m,
            dew_point_c=-1.0,
            cloud_cover_pct=cloud,
            wind_ms=wind,
            soil_temp_c=None,
        )
        for h in range(hours)
    ]


class _ArchiveWeatherFake:
    def __init__(
        self,
        archive_points: list[HourlyPoint],
        *,
        fail_archive: bool = False,
        fetched_at: datetime | None = None,
    ) -> None:
        self._archive_points = archive_points
        self._fail_archive = fail_archive
        self._fetched_at = fetched_at or datetime(2026, 12, 20, 16, 0, tzinfo=IST)
        self.archive_calls = 0

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon, anchor_date)
        return WeatherResult(points=(), source="live", fetched_at=self._fetched_at)

    def fetch_past_hourly(self, lat: float, lon: float, *, past_days: int) -> WeatherResult:
        _ = (lat, lon, past_days)
        if self._fail_archive:
            raise UpstreamUnavailable("past down")
        return WeatherResult(
            points=tuple(self._archive_points), source="live", fetched_at=self._fetched_at
        )

    def fetch_archive_range(
        self, lat: float, lon: float, *, start_date: date, end_date: date
    ) -> WeatherResult:
        _ = (lat, lon, start_date, end_date)
        self.archive_calls += 1
        if self._fail_archive:
            raise UpstreamUnavailable("archive down")
        return WeatherResult(
            points=tuple(self._archive_points), source="live", fetched_at=self._fetched_at
        )


def test_parse_analytics_months_and_bounds() -> None:
    assert parse_analytics_months(None) == 12
    assert parse_analytics_months("1") == 1
    assert parse_analytics_months("12") == 12
    for bad in ("", "0", "-1", "13", "99", "abc", "3.5"):
        try:
            parse_analytics_months(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for {bad!r}")

    assert month_keys_ending_at(date(2026, 12, 20), 3) == ("2026-10", "2026-11", "2026-12")
    # Leap year check (2024-02 has 29 days)
    assert month_date_bounds("2024-02") == (date(2024, 2, 1), date(2024, 2, 29))


def test_compute_period_change_pct_requires_60_nights() -> None:
    assert compute_period_change_pct(10, 59, 8, 90) is None
    assert compute_period_change_pct(10, 90, 8, 59) is None
    assert compute_period_change_pct(10, 90, 0, 90) is None
    assert compute_period_change_pct(12, 90, 10, 90) == 20.0


def test_aggregate_analytics_empty_partial_all_low_all_high_missing_hours_and_determinism() -> None:
    config = load_thresholds()
    month_keys = ("2026-11", "2026-12")

    # Empty
    empty = aggregate_analytics(
        recent_nights=[],
        month_keys=month_keys,
        cached_months={},
        raw_points_by_anchor={},
        crops=(CropClass.SENSITIVE,),
        field_position=FieldPosition.LOW_LYING,
        config=config,
    )
    assert empty.months == []
    assert empty.summary.high_nights_12m == 0
    assert empty.summary.worst_month is None
    assert empty.note == ANALYTICS_NOTE

    # All-LOW + missing hours (<6 usable ignored) + partial month + consecutive HIGH run
    pts: list[HourlyPoint] = []
    pts.extend(_night_points(date(2026, 11, 5), temp_2m=15.0, cloud=90.0, wind=4.0))
    pts.extend(_night_points(date(2026, 11, 6), temp_2m=1.0, hours=3))  # insufficient, skipped
    pts.extend(_night_points(date(2026, 12, 10), temp_2m=1.0))  # HIGH
    pts.extend(_night_points(date(2026, 12, 11), temp_2m=0.5))  # HIGH
    pts.extend(_night_points(date(2026, 12, 12), temp_2m=1.2))  # HIGH
    pts.extend(_night_points(date(2026, 12, 15), temp_2m=14.0, cloud=80.0, wind=4.0))  # LOW

    bucketed = group_points_by_ist_anchor(pts)
    r1 = aggregate_analytics(
        recent_nights=[],
        month_keys=month_keys,
        cached_months={},
        raw_points_by_anchor=bucketed,
        crops=(CropClass.SENSITIVE,),
        field_position=FieldPosition.LOW_LYING,
        config=config,
    )
    r2 = aggregate_analytics(
        recent_nights=[],
        month_keys=month_keys,
        cached_months={},
        raw_points_by_anchor=bucketed,
        crops=(CropClass.SENSITIVE,),
        field_position=FieldPosition.LOW_LYING,
        config=config,
    )
    assert r1 == r2
    assert r1.summary.high_nights_12m == 3
    assert r1.summary.worst_month == "2026-12"
    assert r1.summary.first_frost_date == "2026-12-10"
    assert r1.summary.last_frost_date == "2026-12-12"
    assert r1.summary.longest_high_run == 3
    assert r1.summary.coldest_date == "2026-12-11"
    assert r1.summary.this_winter_vs_last_pct is None


def test_analytics_route_validation_caching_and_partial_fallback() -> None:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    clock = _FixedClock(now)
    store = MemoryStore()
    pts = _night_points(date(2026, 11, 15), temp_2m=1.5) + _night_points(
        date(2026, 12, 10), temp_2m=1.0
    )
    weather = _ArchiveWeatherFake(pts, fetched_at=now)
    api.configure_dependencies(store=store, weather_live=weather, clock=clock)

    create = api.handler(
        _make_event(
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
        ),
        _FakeLambdaContext(),
    )
    hh_id = str(json.loads(create["body"])["household_id"])

    # Invalid months bounds -> 400
    for bad in ("0", "13", "abc"):
        bad_resp = api.handler(
            _make_event("GET", f"/households/{hh_id}/analytics", query={"months": bad}),
            _FakeLambdaContext(),
        )
        assert bad_resp["statusCode"] == 400
        assert json.loads(bad_resp["body"])["error"]["code"] == "invalid_input"

    # First call populates monthly cache
    ok1 = api.handler(
        _make_event("GET", f"/households/{hh_id}/analytics", query={"months": "2"}),
        _FakeLambdaContext(),
    )
    assert ok1["statusCode"] == 200
    body1 = json.loads(ok1["body"])
    assert body1["data_source"] == "recomputed"
    assert len(body1["months"]) == 2
    assert weather.archive_calls == 1

    # Second call hits monthly cache -> zero additional archive calls
    ok2 = api.handler(
        _make_event("GET", f"/households/{hh_id}/analytics", query={"months": "2"}),
        _FakeLambdaContext(),
    )
    assert ok2["statusCode"] == 200
    assert weather.archive_calls == 1

    # Weather archive failure returns cached months + partial note instead of 500
    api.configure_dependencies(
        store=store, weather_live=_ArchiveWeatherFake([], fail_archive=True), clock=clock
    )
    part = api.handler(
        _make_event("GET", f"/households/{hh_id}/analytics", query={"months": "3"}),
        _FakeLambdaContext(),
    )
    assert part["statusCode"] == 200
    part_body = json.loads(part["body"])
    assert part_body["note"] == ANALYTICS_PARTIAL_NOTE
    assert len(part_body["months"]) == 2  # previously cached 2 months still served

    # Expired household -> 404
    store.force_expire(f"HH#{hh_id}", "PROFILE", ttl=int(now.timestamp()) - 10)
    exp = api.handler(
        _make_event("GET", f"/households/{hh_id}/analytics"),
        _FakeLambdaContext(),
    )
    assert exp["statusCode"] == 404


def test_open_meteo_archive_range_url_params() -> None:
    captured: list[str] = []

    def fake_get(url: str, timeout: float) -> tuple[int, str]:
        assert timeout == 10.0
        captured.append(url)
        return 200, json.dumps(
            {
                "hourly_units": {"wind_speed_10m": "m/s"},
                "hourly": {
                    "time": ["2026-01-14T04:00"],
                    "temperature_2m": [1.5],
                    "dew_point_2m": [-1.0],
                    "cloud_cover": [0.0],
                    "wind_speed_10m": [0.5],
                },
            }
        )

    provider = OpenMeteoProvider(
        clock=_FixedClock(datetime(2026, 12, 20, 16, 0, tzinfo=IST)),
        http_get=fake_get,
    )
    res = provider.fetch_archive_range(
        28.304,
        74.961,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
    )
    assert len(res.points) == 1
    assert "archive-api.open-meteo.com/v1/archive" in captured[0]
    assert "start_date=2026-01-01" in captured[0]
    assert "end_date=2026-01-31" in captured[0]
    assert "wind_speed_unit=ms" in captured[0]
    assert "timezone=Asia%2FKolkata" in captured[0]
