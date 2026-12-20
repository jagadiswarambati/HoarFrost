"""Single-table Store port protocol and domain error for conditional/rate-limit outcomes."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Protocol

from hoarfrost.domain.households import HouseholdProfile
from hoarfrost.ports.weather import CacheEntry


class AlreadyExists(Exception):
    """Raised when a conditional write fails because the item already exists."""


class RateLimitExceeded(Exception):
    """Raised when a per-household daily counter exceeds its configured cap."""


class Store(Protocol):
    """Persistence port for Hoarfrost's single DynamoDB table (all reads check TTL)."""

    def create_household(self, profile: HouseholdProfile) -> None:
        """Persist a new household profile and index entry conditionally (E29)."""
        ...

    def get_household(self, household_id: str, *, now: datetime) -> HouseholdProfile | None:
        """Return household profile if present and not expired relative to ``now``."""
        ...

    def list_household_ids(self, *, now: datetime) -> list[str]:
        """Return non-expired household ids from INDEX#HOUSEHOLDS."""
        ...

    def put_assessment(
        self,
        household_id: str,
        anchor_date: date,
        kind: str,
        payload: dict[str, Any],
        *,
        ttl: int,
        if_not_exists: bool = False,
    ) -> None:
        """Store an assessment snapshot under ``ASSESS#{anchor}#{kind}``."""
        ...

    def get_assessment(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        """Return an assessment snapshot if present and unexpired."""
        ...

    def get_weather_cache(
        self, lat_rounded: float, lon_rounded: float, anchor_date: date, *, now: datetime
    ) -> CacheEntry | None:
        """Return cached weather entry if present and not expired (E6, R-5)."""
        ...

    def put_weather_cache(
        self,
        lat_rounded: float,
        lon_rounded: float,
        anchor_date: date,
        entry: CacheEntry,
        *,
        ttl: int,
    ) -> None:
        """Persist a weather cache entry under ``CACHE#{lat},{lon} / FORECAST#{anchor}``."""
        ...

    def increment_daily_counter(
        self,
        household_id: str,
        yyyymmdd: str,
        name: str,
        *,
        limit: int,
        ttl: int,
        now: datetime,
    ) -> int:
        """Atomically increment a daily counter up to ``limit``; raises RateLimitExceeded."""
        ...

    def put_call(
        self,
        household_id: str,
        anchor_date: date,
        kind: str,
        payload: dict[str, Any],
        *,
        ttl: int,
        if_not_exists: bool = True,
    ) -> None:
        """Store a call record under ``CALL#{anchor}#{kind}`` (audio_key only, never URL)."""
        ...

    def get_call(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        """Return a stored call record if present and unexpired."""
        ...

    def put_action(
        self,
        household_id: str,
        anchor_date: date,
        action_id: str,
        payload: dict[str, Any],
        *,
        ttl: int,
        if_not_exists: bool = True,
    ) -> None:
        """Create an action confirmation item under ``ACT#{anchor}#{action_id}``."""
        ...

    def get_action(
        self, household_id: str, anchor_date: date, action_id: str, *, now: datetime
    ) -> dict[str, Any] | None:
        """Return an action item if present and unexpired."""
        ...

    def list_actions(
        self, household_id: str, anchor_date: date, *, now: datetime
    ) -> list[dict[str, Any]]:
        """Return all unexpired action items for ``household_id`` and ``anchor_date``."""
        ...

    def update_action_status(
        self,
        household_id: str,
        anchor_date: date,
        action_id: str,
        *,
        expected_status: str,
        new_status: str,
        updated_at: str,
        ttl: int,
    ) -> dict[str, Any]:
        """Conditionally update an action's status; raises AlreadyExists on state mismatch."""
        ...

    def put_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        payload: dict[str, Any],
        *,
        ttl: int,
    ) -> None:
        """Store minimal ephemeral advisor context (no raw question or chat history)."""
        ...

    def get_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        *,
        now: datetime,
    ) -> dict[str, Any] | None:
        """Return unexpired advisor context metadata if present."""
        ...

    def put_monthly_cache(
        self,
        lat_rounded: float,
        lon_rounded: float,
        crop_key: str,
        field_position: str,
        month_key: str,
        payload: dict[str, Any],
        *,
        ttl: int,
    ) -> None:
        """Cache computed monthly frost aggregate (closed months long TTL, current short)."""
        ...

    def get_monthly_cache(
        self,
        lat_rounded: float,
        lon_rounded: float,
        crop_key: str,
        field_position: str,
        month_key: str,
        *,
        now: datetime,
    ) -> dict[str, Any] | None:
        """Return unexpired cached monthly frost aggregate if present."""
        ...
