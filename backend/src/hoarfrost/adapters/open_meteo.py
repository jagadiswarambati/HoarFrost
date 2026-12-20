"""Open-Meteo HTTP adapter with Pydantic validation, 3 s timeout, and bounded retries (E4, E5)."""

from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import IST
from hoarfrost.ports.clock import Clock
from hoarfrost.ports.weather import WeatherResult

DEFAULT_BASE_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DEFAULT_TIMEOUT_SECONDS = 3.0
MAX_RETRIES = 2
BASE_BACKOFF_SECONDS = 0.25

HOURLY_FIELDS = (
    "temperature_2m",
    "dew_point_2m",
    "cloud_cover",
    "wind_speed_10m",
    "soil_temperature_0cm",
)

HttpGetFn = Callable[[str, float], tuple[int, str]]
SleepFn = Callable[[float], None]
JitterFn = Callable[[float], float]


class OpenMeteoHourlyUnits(BaseModel):
    """Expected unit metadata from Open-Meteo hourly response."""

    model_config = ConfigDict(extra="ignore")

    wind_speed_10m: str


class OpenMeteoHourly(BaseModel):
    """Hourly arrays returned by Open-Meteo forecast or archive APIs."""

    model_config = ConfigDict(extra="ignore")

    time: list[str]
    temperature_2m: list[float | None]
    dew_point_2m: list[float | None]
    cloud_cover: list[float | None]
    wind_speed_10m: list[float | None]
    soil_temperature_0cm: list[float | None] | None = None


class OpenMeteoPayload(BaseModel):
    """Top-level validated Open-Meteo JSON response."""

    model_config = ConfigDict(extra="ignore")

    hourly_units: OpenMeteoHourlyUnits
    hourly: OpenMeteoHourly


def parse_open_meteo_hourly(raw: dict[str, Any]) -> tuple[HourlyPoint, ...]:
    """Validate an Open-Meteo payload dict and convert it to HourlyPoint tuples.

    Enforces ``wind_speed_10m == "m/s"`` (E4), equal array lengths, and range validators.
    """
    payload = OpenMeteoPayload.model_validate(raw)
    if payload.hourly_units.wind_speed_10m != "m/s":
        raise ValueError(
            f"Expected wind_speed_10m unit 'm/s', got {payload.hourly_units.wind_speed_10m!r}"
        )

    hourly = payload.hourly
    expected_len = len(hourly.time)
    arrays: list[list[float | None]] = [
        hourly.temperature_2m,
        hourly.dew_point_2m,
        hourly.cloud_cover,
        hourly.wind_speed_10m,
    ]
    if hourly.soil_temperature_0cm is not None:
        arrays.append(hourly.soil_temperature_0cm)
    if any(len(arr) != expected_len for arr in arrays):
        raise ValueError("Open-Meteo hourly array lengths do not match time array")

    points: list[HourlyPoint] = []
    for idx, ts_str in enumerate(hourly.time):
        parsed_dt = datetime.fromisoformat(ts_str)
        aware_dt = parsed_dt.replace(tzinfo=IST) if parsed_dt.tzinfo is None else parsed_dt
        soil = hourly.soil_temperature_0cm[idx] if hourly.soil_temperature_0cm is not None else None
        points.append(
            HourlyPoint(
                time=aware_dt,
                temp_2m_c=hourly.temperature_2m[idx],
                dew_point_c=hourly.dew_point_2m[idx],
                cloud_cover_pct=hourly.cloud_cover[idx],
                wind_ms=hourly.wind_speed_10m[idx],
                soil_temp_c=soil,
            )
        )
    return tuple(points)


def _default_http_get(url: str, timeout: float) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return int(exc.code), body


def _default_jitter(delay: float) -> float:
    return delay * (0.75 + random.random() * 0.5)


class OpenMeteoProvider:
    """Fetches hourly forecast data from Open-Meteo with bounded retries and validation."""

    def __init__(
        self,
        *,
        clock: Clock,
        base_url: str = DEFAULT_BASE_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = MAX_RETRIES,
        http_get: HttpGetFn = _default_http_get,
        sleep: SleepFn = time.sleep,
        jitter: JitterFn = _default_jitter,
    ) -> None:
        self._clock = clock
        self._base_url = base_url
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._http_get = http_get
        self._sleep = sleep
        self._jitter = jitter

    def _build_url(
        self, lat: float, lon: float, *, past_days: int = 1, forecast_days: int = 3
    ) -> str:
        params = urllib.parse.urlencode(
            {
                "latitude": round(lat, 2),
                "longitude": round(lon, 2),
                "hourly": ",".join(HOURLY_FIELDS),
                "wind_speed_unit": "ms",
                "timezone": "Asia/Kolkata",
                "past_days": past_days,
                "forecast_days": forecast_days,
            }
        )
        return f"{self._base_url}?{params}"

    def _fetch_url(self, url: str, *, timeout_seconds: float | None = None) -> WeatherResult:
        last_error: str = "unknown error"
        req_timeout = self._timeout_seconds if timeout_seconds is None else timeout_seconds

        for attempt in range(self._max_retries + 1):
            try:
                status, body = self._http_get(url, req_timeout)
            except (TimeoutError, urllib.error.URLError, OSError) as exc:
                last_error = f"transport error: {type(exc).__name__}"
                if attempt < self._max_retries:
                    self._sleep(self._jitter(BASE_BACKOFF_SECONDS * (2**attempt)))
                    continue
                raise UpstreamUnavailable(f"Open-Meteo unavailable: {last_error}") from exc

            if status == 429 or status >= 500:
                last_error = f"HTTP {status}"
                if attempt < self._max_retries:
                    self._sleep(self._jitter(BASE_BACKOFF_SECONDS * (2**attempt)))
                    continue
                raise UpstreamUnavailable(f"Open-Meteo unavailable: {last_error}")

            if status < 200 or status >= 300:
                raise UpstreamUnavailable(f"Open-Meteo rejected request: HTTP {status}")

            try:
                raw = json.loads(body)
                if not isinstance(raw, dict):
                    raise ValueError("Expected top-level JSON object")
                points = parse_open_meteo_hourly(raw)
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                raise UpstreamUnavailable(f"Invalid Open-Meteo payload: {exc}") from exc

            return WeatherResult(
                points=points,
                source="live",
                fetched_at=self._clock.now(),
            )

        raise UpstreamUnavailable(f"Open-Meteo unavailable: {last_error}")

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        """Fetch hourly forecast points covering ``anchor_date``'s night window (units: °C, m/s)."""
        _ = anchor_date
        return self._fetch_url(self._build_url(lat, lon, past_days=1, forecast_days=3))

    def fetch_past_hourly(self, lat: float, lon: float, *, past_days: int) -> WeatherResult:
        """Fetch past hourly model weather via Open-Meteo forecast ``past_days`` (1..92)."""
        clamped = max(1, min(92, int(past_days)))
        return self._fetch_url(self._build_url(lat, lon, past_days=clamped, forecast_days=1))

    def fetch_archive_range(
        self,
        lat: float,
        lon: float,
        *,
        start_date: date,
        end_date: date,
        archive_url: str = DEFAULT_ARCHIVE_URL,
    ) -> WeatherResult:
        """Fetch historical hourly model weather from Open-Meteo Archive API.

        Verified parameters: ``latitude``, ``longitude``, ``start_date``, ``end_date``,
        ``hourly`` (``temperature_2m,dew_point_2m,cloud_cover,wind_speed_10m``),
        ``wind_speed_unit=ms``, ``timezone=Asia/Kolkata``.
        """
        params = urllib.parse.urlencode(
            {
                "latitude": round(lat, 2),
                "longitude": round(lon, 2),
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "hourly": ",".join(HOURLY_FIELDS[:4]),
                "wind_speed_unit": "ms",
                "timezone": "Asia/Kolkata",
            }
        )
        return self._fetch_url(f"{archive_url}?{params}", timeout_seconds=10.0)
