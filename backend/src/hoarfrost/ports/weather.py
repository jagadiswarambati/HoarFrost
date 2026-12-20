"""Weather provider and cache port protocols with expiry rules (E6)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, field_validator

from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import ensure_aware

DataSource = Literal["live", "cache", "replay"]
CACHE_TTL = timedelta(hours=12)


class WeatherResult(BaseModel):
    """Hourly weather points returned by any WeatherProvider implementation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    points: tuple[HourlyPoint, ...]
    source: DataSource
    fetched_at: datetime
    label: str | None = None

    @field_validator("fetched_at")
    @classmethod
    def _aware_fetched_at(cls, value: datetime) -> datetime:
        return ensure_aware(value)


class CacheEntry(BaseModel):
    """Cached weather result with explicit expiry checked on every read (E6, R-5)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result: WeatherResult
    fetched_at: datetime
    expires_at: datetime

    @field_validator("fetched_at", "expires_at")
    @classmethod
    def _aware_times(cls, value: datetime) -> datetime:
        return ensure_aware(value)

    def is_expired(self, now: datetime) -> bool:
        """Return True when ``now`` is at or after ``expires_at`` (12-hour boundary)."""
        return ensure_aware(now) >= self.expires_at


class WeatherProvider(Protocol):
    """Provides hourly weather data covering the night window for an anchor date."""

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        """Return weather observations for ``(lat, lon)`` and ``anchor_date``."""
        ...


class WeatherCache(Protocol):
    """Cache port for storing and reading WeatherResult entries (implemented in L5)."""

    def get(self, lat: float, lon: float, anchor_date: date) -> CacheEntry | None:
        """Return a stored cache entry or None if absent."""
        ...

    def put(self, lat: float, lon: float, anchor_date: date, entry: CacheEntry) -> None:
        """Persist a cache entry."""
        ...
