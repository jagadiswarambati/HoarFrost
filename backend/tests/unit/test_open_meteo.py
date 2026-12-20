"""Unit tests for the Open-Meteo weather adapter (E4, E5)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from hoarfrost.adapters.open_meteo import OpenMeteoProvider
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.timeutil import IST, night_anchor_date

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLE_JSON = (FIXTURES / "open_meteo_sample.json").read_text(encoding="utf-8")


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def _ok_http(url: str, timeout: float) -> tuple[int, str]:
    _ = (url, timeout)
    return 200, SAMPLE_JSON


def test_rounds_coordinates_and_requests_required_params() -> None:
    seen_urls: list[str] = []
    seen_timeouts: list[float] = []

    def fake_get(url: str, timeout: float) -> tuple[int, str]:
        seen_urls.append(url)
        seen_timeouts.append(timeout)
        return 200, SAMPLE_JSON

    provider = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=IST)),
        http_get=fake_get,
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    res = provider.get_window(28.3049, 74.9611, date(2026, 12, 20))
    assert res.source == "live"
    assert len(seen_urls) == 1
    assert seen_timeouts == [3.0]
    url = seen_urls[0]
    assert "latitude=28.3" in url
    assert "longitude=74.96" in url
    assert "wind_speed_unit=ms" in url
    assert "timezone=Asia%2FKolkata" in url
    assert "past_days=1" in url
    assert "forecast_days=3" in url
    assert "soil_temperature_0cm" in url
    assert len(res.points) == 18
    # None values preserved from sample fixture
    assert any(p.temp_2m_c is None for p in res.points)


def test_window_covered_at_0200_and_1600() -> None:
    provider = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 2, 0, tzinfo=IST)),
        http_get=_ok_http,
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    anchor_02 = night_anchor_date(datetime(2026, 12, 20, 2, 0, tzinfo=IST))
    res_02 = provider.get_window(28.3, 74.96, anchor_02)
    times_02 = {p.time.astimezone(IST) for p in res_02.points}
    assert datetime(2026, 12, 19, 22, 0, tzinfo=IST) in times_02
    assert datetime(2026, 12, 20, 6, 0, tzinfo=IST) in times_02

    anchor_16 = night_anchor_date(datetime(2026, 12, 20, 16, 0, tzinfo=IST))
    res_16 = provider.get_window(28.3, 74.96, anchor_16)
    times_16 = {p.time.astimezone(IST) for p in res_16.points}
    assert datetime(2026, 12, 20, 22, 0, tzinfo=IST) in times_16
    assert datetime(2026, 12, 21, 6, 0, tzinfo=IST) in times_16


def test_retries_429_then_succeeds_with_backoff() -> None:
    attempts = 0
    sleeps: list[float] = []

    def fake_get(url: str, timeout: float) -> tuple[int, str]:
        nonlocal attempts
        _ = (url, timeout)
        attempts += 1
        if attempts == 1:
            return 429, "rate limited"
        return 200, SAMPLE_JSON

    provider = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=fake_get,
        sleep=sleeps.append,
        jitter=lambda d: d,
    )
    res = provider.get_window(28.3, 74.96, date(2026, 12, 20))
    assert res.source == "live"
    assert attempts == 2
    assert len(sleeps) == 1
    assert sleeps[0] > 0


def test_retries_exhausted_on_5xx_and_timeout() -> None:
    sleeps: list[float] = []
    calls = 0

    def always_503(url: str, timeout: float) -> tuple[int, str]:
        nonlocal calls
        _ = (url, timeout)
        calls += 1
        return 503, "unavailable"

    provider = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=always_503,
        sleep=sleeps.append,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider.get_window(28.3, 74.96, date(2026, 12, 20))
    assert calls == 3  # 1 initial + 2 retries
    assert len(sleeps) == 2
    assert sleeps[1] > sleeps[0]

    timeout_calls = 0

    def always_timeout(url: str, timeout: float) -> tuple[int, str]:
        nonlocal timeout_calls
        _ = (url, timeout)
        timeout_calls += 1
        raise TimeoutError("timed out")

    provider_to = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=always_timeout,
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider_to.get_window(28.3, 74.96, date(2026, 12, 20))
    assert timeout_calls == 3


def test_4xx_other_than_429_is_not_retried() -> None:
    calls = 0

    def bad_request(url: str, timeout: float) -> tuple[int, str]:
        nonlocal calls
        _ = (url, timeout)
        calls += 1
        return 400, "bad request"

    provider = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=bad_request,
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider.get_window(28.3, 74.96, date(2026, 12, 20))
    assert calls == 1


def test_malformed_json_and_wrong_wind_unit_rejected() -> None:
    provider_bad_json = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=lambda *_: (200, "{not valid json"),
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider_bad_json.get_window(28.3, 74.96, date(2026, 12, 20))

    kmh_data: dict[str, Any] = json.loads(SAMPLE_JSON)
    kmh_data["hourly_units"]["wind_speed_10m"] = "km/h"
    provider_kmh = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=lambda *_: (200, json.dumps(kmh_data)),
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable, match="wind_speed_10m"):
        provider_kmh.get_window(28.3, 74.96, date(2026, 12, 20))


def test_out_of_range_and_mismatched_lengths_rejected() -> None:
    bad_range: dict[str, Any] = json.loads(SAMPLE_JSON)
    bad_range["hourly"]["cloud_cover"][0] = 150
    provider_range = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=lambda *_: (200, json.dumps(bad_range)),
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider_range.get_window(28.3, 74.96, date(2026, 12, 20))

    bad_len: dict[str, Any] = json.loads(SAMPLE_JSON)
    bad_len["hourly"]["wind_speed_10m"] = bad_len["hourly"]["wind_speed_10m"][:-1]
    provider_len = OpenMeteoProvider(
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=UTC)),
        http_get=lambda *_: (200, json.dumps(bad_len)),
        sleep=lambda _: None,
        jitter=lambda d: d,
    )
    with pytest.raises(UpstreamUnavailable):
        provider_len.get_window(28.3, 74.96, date(2026, 12, 20))
