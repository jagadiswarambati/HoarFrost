"""Unit tests for CachingProvider and exact 12-hour cache expiry boundary (E6)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from hoarfrost.adapters.caching_weather import CachingProvider
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import IST
from hoarfrost.ports.weather import CACHE_TTL, CacheEntry, WeatherResult


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class _MemCache:
    def __init__(self) -> None:
        self.data: dict[tuple[float, float, date], CacheEntry] = {}

    def get(self, lat: float, lon: float, anchor_date: date) -> CacheEntry | None:
        return self.data.get((lat, lon, anchor_date))

    def put(self, lat: float, lon: float, anchor_date: date, entry: CacheEntry) -> None:
        self.data[(lat, lon, anchor_date)] = entry


class _FakeLive:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon, anchor_date)
        self.calls += 1
        if self.fail:
            raise UpstreamUnavailable("upstream down")
        return WeatherResult(
            points=(HourlyPoint(time=datetime(2026, 12, 20, 22, 0, tzinfo=IST), temp_2m_c=4.0),),
            source="live",
            fetched_at=datetime(2026, 12, 20, 12, 0, tzinfo=IST),
        )


def test_cache_hit_before_12h_and_expired_at_exact_12h() -> None:
    t0 = datetime(2026, 12, 20, 12, 0, tzinfo=IST)
    clock = _FakeClock(t0)
    cache = _MemCache()
    live = _FakeLive()
    provider = CachingProvider(live=live, cache=cache, clock=clock)

    first = provider.get_window(28.304, 74.961, date(2026, 12, 20))
    assert first.source == "live"
    assert live.calls == 1

    # 1 second before 12 hours -> still valid cache hit
    clock.current = t0 + CACHE_TTL - timedelta(seconds=1)
    second = provider.get_window(28.304, 74.961, date(2026, 12, 20))
    assert second.source == "cache"
    assert live.calls == 1

    # Exactly 12 hours -> expired, must re-fetch live
    clock.current = t0 + CACHE_TTL
    third = provider.get_window(28.304, 74.961, date(2026, 12, 20))
    assert third.source == "live"
    assert live.calls == 2


def test_live_failure_falls_back_to_valid_cache_only() -> None:
    t0 = datetime(2026, 12, 20, 12, 0, tzinfo=IST)
    clock = _FakeClock(t0)
    cache = _MemCache()
    good_live = _FakeLive(fail=False)
    CachingProvider(live=good_live, cache=cache, clock=clock).get_window(
        28.3, 74.96, date(2026, 12, 20)
    )

    # Valid cache + prefer_live with failing live -> returns cache fallback
    clock.current = t0 + timedelta(hours=2)
    failing_live = _FakeLive(fail=True)
    res = CachingProvider(live=failing_live, cache=cache, clock=clock, prefer_live=True).get_window(
        28.3, 74.96, date(2026, 12, 20)
    )
    assert res.source == "cache"
    assert failing_live.calls == 1

    # Expired cache + failing live -> raises UpstreamUnavailable
    clock.current = t0 + CACHE_TTL
    with pytest.raises(UpstreamUnavailable):
        CachingProvider(live=failing_live, cache=cache, clock=clock).get_window(
            28.3, 74.96, date(2026, 12, 20)
        )
