"""In-memory Store fake for fast offline tests (mirrors DynamoDB TTL and conditional rules)."""

from __future__ import annotations

import threading
from datetime import date, datetime
from typing import Any

from hoarfrost.domain.households import HouseholdProfile
from hoarfrost.domain.timeutil import ensure_aware
from hoarfrost.ports.store import AlreadyExists, RateLimitExceeded
from hoarfrost.ports.weather import CacheEntry


def _is_alive(ttl: int, now: datetime) -> bool:
    return ttl > int(ensure_aware(now).timestamp())


class MemoryStore:
    """Thread-unsafe in-memory fake implementing the Store port and WeatherCache adapter."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create_household(self, profile: HouseholdProfile) -> None:
        pk = f"HH#{profile.household_id}"
        sk = "PROFILE"
        if (pk, sk) in self._items:
            raise AlreadyExists(f"Household already exists: {pk}")
        item = profile.model_dump(mode="json")
        self._items[(pk, sk)] = item
        self._items[("INDEX#HOUSEHOLDS", pk)] = {
            "household_id": profile.household_id,
            "ttl": profile.ttl,
        }

    def get_household(self, household_id: str, *, now: datetime) -> HouseholdProfile | None:
        item = self._items.get((f"HH#{household_id}", "PROFILE"))
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        return HouseholdProfile.model_validate(item)

    def list_household_ids(self, *, now: datetime) -> list[str]:
        result: list[str] = []
        for (pk, _sk), item in sorted(self._items.items()):
            if pk == "INDEX#HOUSEHOLDS" and _is_alive(int(item["ttl"]), now):
                result.append(str(item["household_id"]))
        return result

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
        key = (f"HH#{household_id}", f"ASSESS#{anchor_date.isoformat()}#{kind}")
        if if_not_exists and key in self._items:
            raise AlreadyExists(f"Assessment already exists: {key}")
        self._items[key] = {"payload": payload, "ttl": ttl}

    def get_assessment(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        key = (f"HH#{household_id}", f"ASSESS#{anchor_date.isoformat()}#{kind}")
        item = self._items.get(key)
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        payload = item["payload"]
        return payload if isinstance(payload, dict) else None

    def get_weather_cache(
        self, lat_rounded: float, lon_rounded: float, anchor_date: date, *, now: datetime
    ) -> CacheEntry | None:
        pk = f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}"
        sk = f"FORECAST#{anchor_date.isoformat()}"
        item = self._items.get((pk, sk))
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        entry = CacheEntry.model_validate(item["entry"])
        if entry.is_expired(now):
            return None
        return entry

    def put_weather_cache(
        self,
        lat_rounded: float,
        lon_rounded: float,
        anchor_date: date,
        entry: CacheEntry,
        *,
        ttl: int,
    ) -> None:
        pk = f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}"
        sk = f"FORECAST#{anchor_date.isoformat()}"
        self._items[(pk, sk)] = {"entry": entry.model_dump(mode="json"), "ttl": ttl}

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
        key = (f"HH#{household_id}", f"COUNTER#{yyyymmdd}#{name}")
        existing = self._items.get(key)
        current = (
            int(existing["count"]) if (existing and _is_alive(int(existing["ttl"]), now)) else 0
        )
        if current >= limit:
            raise RateLimitExceeded(f"Daily cap reached for {name} ({limit})")
        new_count = current + 1
        self._items[key] = {"count": new_count, "ttl": ttl}
        return new_count

    def force_expire(self, pk: str, sk: str, *, ttl: int) -> None:
        """Test helper simulating DynamoDB TTL deletion lag (item present but expired)."""
        with self._lock:
            if (pk, sk) in self._items:
                self._items[(pk, sk)]["ttl"] = ttl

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
        key = (f"HH#{household_id}", f"CALL#{anchor_date.isoformat()}#{kind}")
        with self._lock:
            if if_not_exists and key in self._items:
                raise AlreadyExists(f"Call already exists: {key}")
            self._items[key] = {"payload": dict(payload), "ttl": ttl}

    def get_call(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        key = (f"HH#{household_id}", f"CALL#{anchor_date.isoformat()}#{kind}")
        with self._lock:
            item = self._items.get(key)
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        payload = item["payload"]
        return dict(payload) if isinstance(payload, dict) else None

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
        key = (f"HH#{household_id}", f"ACT#{anchor_date.isoformat()}#{action_id}")
        with self._lock:
            if if_not_exists and key in self._items:
                raise AlreadyExists(f"Action already exists: {key}")
            self._items[key] = {"payload": dict(payload), "ttl": ttl}

    def raw_item(self, pk: str, sk: str) -> dict[str, Any] | None:
        """Test helper returning the raw stored item."""
        with self._lock:
            return self._items.get((pk, sk))

    def get_action(
        self, household_id: str, anchor_date: date, action_id: str, *, now: datetime
    ) -> dict[str, Any] | None:
        key = (f"HH#{household_id}", f"ACT#{anchor_date.isoformat()}#{action_id}")
        with self._lock:
            item = self._items.get(key)
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        payload = item["payload"]
        return dict(payload) if isinstance(payload, dict) else None

    def list_actions(
        self, household_id: str, anchor_date: date, *, now: datetime
    ) -> list[dict[str, Any]]:
        pk = f"HH#{household_id}"
        prefix = f"ACT#{anchor_date.isoformat()}#"
        items: list[dict[str, Any]] = []
        with self._lock:
            snapshot = list(self._items.items())
        for (item_pk, item_sk), item in snapshot:
            if item_pk == pk and item_sk.startswith(prefix) and _is_alive(int(item["ttl"]), now):
                payload = item["payload"]
                if isinstance(payload, dict):
                    items.append(dict(payload))
        return sorted(items, key=lambda x: (int(x.get("rank", 99)), str(x.get("action_id", ""))))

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
        key = (f"HH#{household_id}", f"ACT#{anchor_date.isoformat()}#{action_id}")
        with self._lock:
            item = self._items.get(key)
            if item is None:
                raise AlreadyExists("Action missing during conditional update")
            payload = dict(item["payload"])
            if str(payload.get("status", "pending")) != expected_status:
                raise AlreadyExists("Action status changed concurrently")
            payload["status"] = new_status
            payload["updated_at"] = updated_at
            self._items[key] = {"payload": payload, "ttl": ttl}
            return dict(payload)

    def put_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        payload: dict[str, Any],
        *,
        ttl: int,
    ) -> None:
        key = (f"HH#{household_id}", f"ADVCTX#{context_id}")
        with self._lock:
            self._items[key] = {"payload": dict(payload), "ttl": ttl}

    def get_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        *,
        now: datetime,
    ) -> dict[str, Any] | None:
        key = (f"HH#{household_id}", f"ADVCTX#{context_id}")
        with self._lock:
            item = self._items.get(key)
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        payload = item["payload"]
        return dict(payload) if isinstance(payload, dict) else None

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
        pk = f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}"
        sk = f"MONTH#{month_key}#{crop_key}#{field_position}"
        with self._lock:
            self._items[(pk, sk)] = {"payload": dict(payload), "ttl": ttl}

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
        pk = f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}"
        sk = f"MONTH#{month_key}#{crop_key}#{field_position}"
        with self._lock:
            item = self._items.get((pk, sk))
        if item is None or not _is_alive(int(item["ttl"]), now):
            return None
        payload = item["payload"]
        return dict(payload) if isinstance(payload, dict) else None
