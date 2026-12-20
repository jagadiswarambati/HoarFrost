"""DynamoDB single-table adapter tests using moto (E6, E16, E29, R-3, R-5)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import boto3
import pytest
from botocore.exceptions import ClientError
from hoarfrost.adapters.dynamo_store import DynamoStore
from hoarfrost.domain.households import AnimalType, HeaterType, HouseholdProfile
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint
from hoarfrost.domain.timeutil import IST
from hoarfrost.ports.store import AlreadyExists, RateLimitExceeded
from hoarfrost.ports.weather import CacheEntry, WeatherResult
from moto import mock_aws


def _create_table(ddb: Any, name: str = "hoarfrost-test") -> None:
    ddb.create_table(
        TableName=name,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
    )


def _profile(
    hh_id: str, now: datetime, ttl_delta: timedelta = timedelta(days=14)
) -> HouseholdProfile:
    return HouseholdProfile(
        household_id=hh_id,
        first_name="रमेश",
        language="hi-IN",
        lat_rounded=28.3,
        lon_rounded=74.96,
        crops=(CropClass.SENSITIVE,),
        animals=(AnimalType.CALF,),
        heater_type=HeaterType.CHARCOAL,
        field_position=FieldPosition.LOW_LYING,
        created_at=now,
        ttl=int((now + ttl_delta).timestamp()),
    )


@mock_aws
def test_household_crud_conditional_create_and_ttl_lag() -> None:
    ddb = boto3.resource("dynamodb", region_name="ap-south-1")
    _create_table(ddb)
    store = DynamoStore("hoarfrost-test", resource=ddb)
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    hh_id = str(uuid4())
    prof = _profile(hh_id, now)

    store.create_household(prof)
    loaded = store.get_household(hh_id, now=now)
    assert loaded == prof
    assert store.list_household_ids(now=now) == [hh_id]

    # Conditional write race / duplicate creation raises AlreadyExists (E29)
    with pytest.raises(AlreadyExists):
        store.create_household(prof)

    # Item still physically present in DynamoDB, but past ttl -> read returns None (R-5)
    after_ttl = now + timedelta(days=14)
    assert store.get_household(hh_id, now=after_ttl) is None
    assert store.list_household_ids(now=after_ttl) == []


@mock_aws
def test_assessment_conditional_write_and_ttl() -> None:
    ddb = boto3.resource("dynamodb", region_name="ap-south-1")
    _create_table(ddb)
    store = DynamoStore("hoarfrost-test", resource=ddb)
    now = datetime(2026, 12, 20, 16, 0, tzinfo=UTC)
    hh_id = str(uuid4())
    anchor = date(2026, 12, 20)
    ttl = int((now + timedelta(days=7)).timestamp())

    store.put_assessment(hh_id, anchor, "tonight", {"level": "HIGH"}, ttl=ttl, if_not_exists=True)
    with pytest.raises(AlreadyExists):
        store.put_assessment(
            hh_id, anchor, "tonight", {"level": "LOW"}, ttl=ttl, if_not_exists=True
        )

    assert store.get_assessment(hh_id, anchor, "tonight", now=now) == {"level": "HIGH"}
    assert store.get_assessment(hh_id, anchor, "tonight", now=now + timedelta(days=8)) is None


@mock_aws
def test_weather_cache_ttl_lag_and_daily_counters() -> None:
    ddb = boto3.resource("dynamodb", region_name="ap-south-1")
    _create_table(ddb)
    store = DynamoStore("hoarfrost-test", resource=ddb)
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    anchor = date(2026, 12, 20)
    entry = CacheEntry(
        result=WeatherResult(
            points=(HourlyPoint(time=now, temp_2m_c=4.0),),
            source="live",
            fetched_at=now,
        ),
        fetched_at=now,
        expires_at=now + timedelta(hours=12),
    )
    store.put_weather_cache(28.3, 74.96, anchor, entry, ttl=int(entry.expires_at.timestamp()))
    assert store.get_weather_cache(28.3, 74.96, anchor, now=now + timedelta(hours=11)) is not None
    # Exact 12h expiry honoured even while physically present in DynamoDB (E6, R-5)
    assert store.get_weather_cache(28.3, 74.96, anchor, now=now + timedelta(hours=12)) is None

    hh_id = str(uuid4())
    ttl = int((now + timedelta(days=2)).timestamp())
    assert store.increment_daily_counter(hh_id, "20261220", "calls", limit=2, ttl=ttl, now=now) == 1
    assert store.increment_daily_counter(hh_id, "20261220", "calls", limit=2, ttl=ttl, now=now) == 2
    with pytest.raises(RateLimitExceeded):
        store.increment_daily_counter(hh_id, "20261220", "calls", limit=2, ttl=ttl, now=now)


@mock_aws
def test_throttling_retried_with_backoff() -> None:
    ddb = boto3.resource("dynamodb", region_name="ap-south-1")
    _create_table(ddb)
    sleeps: list[float] = []
    store = DynamoStore("hoarfrost-test", resource=ddb, sleep=sleeps.append)
    calls = 0

    def flaky() -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ClientError(
                {"Error": {"Code": "ThrottlingException", "Message": "slow down"}}, "PutItem"
            )
        return "ok"

    assert store._call(flaky) == "ok"
    assert calls == 2
    assert len(sleeps) == 1
