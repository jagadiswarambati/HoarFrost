"""Caching WeatherProvider decorator enforcing the 12-hour expiry rule (E6)."""

from __future__ import annotations

from datetime import date

from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.ports.clock import Clock
from hoarfrost.ports.weather import (
    CACHE_TTL,
    CacheEntry,
    WeatherCache,
    WeatherProvider,
    WeatherResult,
)


class CachingProvider:
    """Wraps a live WeatherProvider with a WeatherCache and strict 12-hour expiry check."""

    def __init__(
        self,
        *,
        live: WeatherProvider,
        cache: WeatherCache,
        clock: Clock,
        prefer_live: bool = False,
    ) -> None:
        self._live = live
        self._cache = cache
        self._clock = clock
        self._prefer_live = prefer_live

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        """Return fresh cached weather (< 12 h) or fetch live and store on success.

        If ``prefer_live=True`` and live fails while a valid (< 12 h) cache exists,
        falls back to the valid cache entry marked ``source="cache"``.
        """
        r_lat = round(lat, 2)
        r_lon = round(lon, 2)
        now = self._clock.now()
        entry = self._cache.get(r_lat, r_lon, anchor_date)
        valid_cache = entry if (entry is not None and not entry.is_expired(now)) else None

        if valid_cache is not None and not self._prefer_live:
            return valid_cache.result.model_copy(update={"source": "cache"})

        try:
            fresh = self._live.get_window(r_lat, r_lon, anchor_date)
        except UpstreamUnavailable:
            if valid_cache is not None:
                return valid_cache.result.model_copy(update={"source": "cache"})
            raise

        self._cache.put(
            r_lat,
            r_lon,
            anchor_date,
            CacheEntry(result=fresh, fetched_at=now, expires_at=now + CACHE_TTL),
        )
        return fresh
