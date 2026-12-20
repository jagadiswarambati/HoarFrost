"""DynamoDB single-table Store adapter (E6, E16, E29, R-3, R-5)."""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from hoarfrost.domain.households import HouseholdProfile
from hoarfrost.domain.timeutil import ensure_aware
from hoarfrost.ports.clock import Clock
from hoarfrost.ports.store import AlreadyExists, RateLimitExceeded, Store
from hoarfrost.ports.weather import CacheEntry

_THROTTLE_CODES = frozenset(
    {
        "ProvisionedThroughputExceededException",
        "ThrottlingException",
        "RequestLimitExceeded",
    }
)


def _to_dynamo(value: Any) -> Any:
    """Recursively convert floats to Decimal for DynamoDB serialization."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value: Any) -> Any:
    """Recursively convert Decimal back to int/float for Pydantic parsing."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


def _is_alive(ttl: Any, now: datetime) -> bool:
    if ttl is None:
        return False
    return int(ttl) > int(ensure_aware(now).timestamp())


def _error_code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


class DynamoStore:
    """Single-table DynamoDB Store adapter with explicit TTL checks and throttling retries."""

    def __init__(
        self,
        table_name: str,
        *,
        resource: Any | None = None,
        max_retries: int = 2,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        ddb = resource if resource is not None else boto3.resource("dynamodb")
        self._table = ddb.Table(table_name)
        self._max_retries = max_retries
        self._sleep = sleep

    def _call(self, fn: Callable[[], Any]) -> Any:
        for attempt in range(self._max_retries + 1):
            try:
                return fn()
            except ClientError as exc:
                if _error_code(exc) in _THROTTLE_CODES and attempt < self._max_retries:
                    delay = 0.1 * (2**attempt) * (0.75 + random.random() * 0.5)
                    self._sleep(delay)
                    continue
                raise

    def create_household(self, profile: HouseholdProfile) -> None:
        pk = f"HH#{profile.household_id}"
        item = _to_dynamo(profile.model_dump(mode="json"))
        item["PK"] = pk
        item["SK"] = "PROFILE"
        try:
            self._call(
                lambda: self._table.put_item(
                    Item=item,
                    ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
                )
            )
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise AlreadyExists(f"Household already exists: {pk}") from exc
            raise
        self._call(
            lambda: self._table.put_item(
                Item={
                    "PK": "INDEX#HOUSEHOLDS",
                    "SK": pk,
                    "household_id": profile.household_id,
                    "ttl": profile.ttl,
                }
            )
        )

    def get_household(self, household_id: str, *, now: datetime) -> HouseholdProfile | None:
        resp = self._call(
            lambda: self._table.get_item(Key={"PK": f"HH#{household_id}", "SK": "PROFILE"})
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        clean = _from_dynamo(item)
        clean.pop("PK", None)
        clean.pop("SK", None)
        return HouseholdProfile.model_validate(clean)

    def list_household_ids(self, *, now: datetime) -> list[str]:
        ids: list[str] = []
        kwargs: dict[str, Any] = {"KeyConditionExpression": Key("PK").eq("INDEX#HOUSEHOLDS")}
        while True:
            resp = self._call(lambda: self._table.query(**kwargs))
            for item in resp.get("Items", []):
                if _is_alive(item.get("ttl"), now):
                    ids.append(str(item["household_id"]))
            last = resp.get("LastEvaluatedKey")
            if not last:
                break
            kwargs["ExclusiveStartKey"] = last
        return sorted(ids)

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
        item: dict[str, Any] = {
            "PK": f"HH#{household_id}",
            "SK": f"ASSESS#{anchor_date.isoformat()}#{kind}",
            "payload_json": json.dumps(payload, sort_keys=True),
            "ttl": ttl,
        }
        kwargs: dict[str, Any] = {"Item": item}
        if if_not_exists:
            kwargs["ConditionExpression"] = "attribute_not_exists(PK) AND attribute_not_exists(SK)"
        try:
            self._call(lambda: self._table.put_item(**kwargs))
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise AlreadyExists("Assessment already exists") from exc
            raise

    def get_assessment(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        resp = self._call(
            lambda: self._table.get_item(
                Key={
                    "PK": f"HH#{household_id}",
                    "SK": f"ASSESS#{anchor_date.isoformat()}#{kind}",
                }
            )
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        parsed = json.loads(str(item["payload_json"]))
        return parsed if isinstance(parsed, dict) else None

    def get_weather_cache(
        self, lat_rounded: float, lon_rounded: float, anchor_date: date, *, now: datetime
    ) -> CacheEntry | None:
        pk = f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}"
        sk = f"FORECAST#{anchor_date.isoformat()}"
        resp = self._call(lambda: self._table.get_item(Key={"PK": pk, "SK": sk}))
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        entry = CacheEntry.model_validate(json.loads(str(item["entry_json"])))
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
        item = {
            "PK": pk,
            "SK": sk,
            "entry_json": entry.model_dump_json(),
            "ttl": ttl,
        }
        self._call(lambda: self._table.put_item(Item=item))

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
        _ = now
        key = {"PK": f"HH#{household_id}", "SK": f"COUNTER#{yyyymmdd}#{name}"}
        try:
            resp = self._call(
                lambda: self._table.update_item(
                    Key=key,
                    UpdateExpression="SET #cnt = if_not_exists(#cnt, :zero) + :one, #ttl = :ttl",
                    ConditionExpression="attribute_not_exists(#cnt) OR #cnt < :limit",
                    ExpressionAttributeNames={"#cnt": "count", "#ttl": "ttl"},
                    ExpressionAttributeValues={":zero": 0, ":one": 1, ":ttl": ttl, ":limit": limit},
                    ReturnValues="UPDATED_NEW",
                )
            )
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise RateLimitExceeded(f"Daily cap reached for {name} ({limit})") from exc
            raise
        return int(resp["Attributes"]["count"])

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
        item: dict[str, Any] = {
            "PK": f"HH#{household_id}",
            "SK": f"CALL#{anchor_date.isoformat()}#{kind}",
            "payload_json": json.dumps(payload, sort_keys=True),
            "ttl": ttl,
        }
        kwargs: dict[str, Any] = {"Item": item}
        if if_not_exists:
            kwargs["ConditionExpression"] = "attribute_not_exists(PK) AND attribute_not_exists(SK)"
        try:
            self._call(lambda: self._table.put_item(**kwargs))
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise AlreadyExists("Call already exists") from exc
            raise

    def get_call(
        self, household_id: str, anchor_date: date, kind: str, *, now: datetime
    ) -> dict[str, Any] | None:
        resp = self._call(
            lambda: self._table.get_item(
                Key={
                    "PK": f"HH#{household_id}",
                    "SK": f"CALL#{anchor_date.isoformat()}#{kind}",
                }
            )
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        parsed = json.loads(str(item["payload_json"]))
        return parsed if isinstance(parsed, dict) else None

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
        item: dict[str, Any] = {
            "PK": f"HH#{household_id}",
            "SK": f"ACT#{anchor_date.isoformat()}#{action_id}",
            "status": str(payload.get("status", "pending")),
            "payload_json": json.dumps(payload, sort_keys=True),
            "ttl": ttl,
        }
        kwargs: dict[str, Any] = {"Item": item}
        if if_not_exists:
            kwargs["ConditionExpression"] = "attribute_not_exists(PK) AND attribute_not_exists(SK)"
        try:
            self._call(lambda: self._table.put_item(**kwargs))
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise AlreadyExists("Action already exists") from exc
            raise

    def get_action(
        self, household_id: str, anchor_date: date, action_id: str, *, now: datetime
    ) -> dict[str, Any] | None:
        resp = self._call(
            lambda: self._table.get_item(
                Key={
                    "PK": f"HH#{household_id}",
                    "SK": f"ACT#{anchor_date.isoformat()}#{action_id}",
                }
            )
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        parsed = json.loads(str(item["payload_json"]))
        if isinstance(parsed, dict):
            parsed["status"] = str(item.get("status", parsed.get("status", "pending")))
            return parsed
        return None

    def list_actions(
        self, household_id: str, anchor_date: date, *, now: datetime
    ) -> list[dict[str, Any]]:
        prefix = f"ACT#{anchor_date.isoformat()}#"
        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("PK").eq(f"HH#{household_id}")
            & Key("SK").begins_with(prefix)
        }
        while True:
            resp = self._call(lambda: self._table.query(**kwargs))
            for item in resp.get("Items", []):
                if _is_alive(item.get("ttl"), now):
                    parsed = json.loads(str(item["payload_json"]))
                    if isinstance(parsed, dict):
                        parsed["status"] = str(item.get("status", parsed.get("status", "pending")))
                        items.append(parsed)
            last = resp.get("LastEvaluatedKey")
            if not last:
                break
            kwargs["ExclusiveStartKey"] = last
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
        existing = self.get_action(
            household_id, anchor_date, action_id, now=datetime.fromisoformat(updated_at)
        )
        if existing is None:
            raise AlreadyExists("Action missing during conditional update")
        updated = dict(existing)
        updated["status"] = new_status
        updated["updated_at"] = updated_at
        key = {
            "PK": f"HH#{household_id}",
            "SK": f"ACT#{anchor_date.isoformat()}#{action_id}",
        }
        try:
            self._call(
                lambda: self._table.update_item(
                    Key=key,
                    UpdateExpression="SET #st = :new_st, payload_json = :pj, #ttl = :ttl",
                    ConditionExpression="#st = :expected",
                    ExpressionAttributeNames={"#st": "status", "#ttl": "ttl"},
                    ExpressionAttributeValues={
                        ":new_st": new_status,
                        ":pj": json.dumps(updated, sort_keys=True),
                        ":ttl": ttl,
                        ":expected": expected_status,
                    },
                )
            )
        except ClientError as exc:
            if _error_code(exc) == "ConditionalCheckFailedException":
                raise AlreadyExists("Action status changed concurrently") from exc
            raise
        return updated

    def put_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        payload: dict[str, Any],
        *,
        ttl: int,
    ) -> None:
        item = {
            "PK": f"HH#{household_id}",
            "SK": f"ADVCTX#{context_id}",
            "payload_json": json.dumps(payload, sort_keys=True),
            "ttl": ttl,
        }
        self._call(lambda: self._table.put_item(Item=item))

    def get_advisor_ctx(
        self,
        household_id: str,
        context_id: str,
        *,
        now: datetime,
    ) -> dict[str, Any] | None:
        resp = self._call(
            lambda: self._table.get_item(
                Key={"PK": f"HH#{household_id}", "SK": f"ADVCTX#{context_id}"}
            )
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        raw = item.get("payload_json")
        if not isinstance(raw, str):
            return None
        parsed = json.loads(raw)
        return dict(parsed) if isinstance(parsed, dict) else None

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
        item = {
            "PK": f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}",
            "SK": f"MONTH#{month_key}#{crop_key}#{field_position}",
            "payload_json": json.dumps(payload, sort_keys=True),
            "ttl": ttl,
        }
        self._call(lambda: self._table.put_item(Item=item))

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
        resp = self._call(
            lambda: self._table.get_item(
                Key={
                    "PK": f"CACHE#{lat_rounded:.2f},{lon_rounded:.2f}",
                    "SK": f"MONTH#{month_key}#{crop_key}#{field_position}",
                }
            )
        )
        item = resp.get("Item")
        if not item or not _is_alive(item.get("ttl"), now):
            return None
        raw = item.get("payload_json")
        if not isinstance(raw, str):
            return None
        parsed = json.loads(raw)
        return dict(parsed) if isinstance(parsed, dict) else None


class StoreWeatherCache:
    """Adapts a Store implementation to the WeatherCache port for CachingProvider."""

    def __init__(self, store: Store, clock: Clock) -> None:
        self._store = store
        self._clock = clock

    def get(self, lat: float, lon: float, anchor_date: date) -> CacheEntry | None:
        return self._store.get_weather_cache(
            round(lat, 2), round(lon, 2), anchor_date, now=self._clock.now()
        )

    def put(self, lat: float, lon: float, anchor_date: date, entry: CacheEntry) -> None:
        ttl = int(entry.expires_at.timestamp())
        self._store.put_weather_cache(round(lat, 2), round(lon, 2), anchor_date, entry, ttl=ttl)
