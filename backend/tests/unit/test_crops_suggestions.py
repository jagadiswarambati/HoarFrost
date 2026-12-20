"""Unit and handler tests for crops.json schema and GET /households/{id}/suggestions (F5)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from aws_lambda_powertools.utilities.typing import LambdaContext
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.crops import (
    SUGGESTIONS_DISCLAIMER,
    compute_crop_suggestions,
    load_crops,
)
from hoarfrost.domain.history import HistoryNight
from hoarfrost.domain.models import HourlyPoint, RiskLevel
from hoarfrost.domain.timeutil import IST, night_anchor_date, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult
from pydantic import ValidationError


class _FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class _FakeLambdaContext(LambdaContext):
    _function_name = "hoarfrost-test"
    _memory_limit_in_mb = 512
    _invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:test"
    _aws_request_id = "ctx-req-sugg"


def _make_event(method: str, path: str, *, body: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": "application/json"},
        "requestContext": {
            "requestId": "req-sugg-1",
            "stage": "$default",
            "http": {"method": method, "path": path},
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


class _BulkColdWeatherFake:
    def __init__(self, anchor: date, now: datetime) -> None:
        start, _ = night_window(anchor)
        self._points = tuple(
            HourlyPoint(
                time=start + timedelta(hours=h),
                temp_2m_c=1.0,
                dew_point_c=-1.0,
                cloud_cover_pct=0.0,
                wind_ms=0.5,
                soil_temp_c=None,
            )
            for h in range(9)
        )
        self._now = now

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon, anchor_date)
        return WeatherResult(points=self._points, source="live", fetched_at=self._now)

    def fetch_past_hourly(self, lat: float, lon: float, *, past_days: int) -> WeatherResult:
        _ = (lat, lon, past_days)
        return WeatherResult(points=self._points, source="live", fetched_at=self._now)


def test_crops_json_schema_and_safety() -> None:
    catalog = load_crops()
    assert len(catalog.crops) >= 8
    assert catalog.reviewed is False
    for crop in catalog.crops:
        assert crop.reviewed is False
        assert crop.source == "unreviewed" or crop.source.startswith("https://")
        combined = f"{crop.notes_en} {crop.notes_hi}".lower()
        for forbidden in ("ml", "mg", "pesticide", "fungicide", "spray", "smoke"):
            assert f" {forbidden} " not in f" {combined} "


def test_crops_json_rejects_bad_source_and_duplicates(tmp_path: Path) -> None:
    bad_path = tmp_path / "bad_crops.json"
    raw = json.loads(
        (Path(__file__).resolve().parents[3] / "backend" / "config" / "crops.json").read_text(
            encoding="utf-8"
        )
    )
    raw["crops"][0]["source"] = "http://insecure.example.com"
    bad_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_crops(bad_path)

    raw["crops"][0]["source"] = "unreviewed"
    raw["crops"][1]["id"] = raw["crops"][0]["id"]
    bad_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_crops(bad_path)


def test_ranking_unknown_crop_many_crops_and_determinism() -> None:
    config = load_thresholds()
    catalog = load_crops()
    nights = [
        HistoryNight(
            date="2026-12-18",
            level=RiskLevel.HIGH,
            min_temp_c=1.0,
            ground_temp_c=-0.5,
            threshold_c=1.0,
            data_source="recomputed",
            actions_done=0,
            actions_total=0,
        ),
        HistoryNight(
            date="2026-12-19",
            level=RiskLevel.WATCH,
            min_temp_c=3.0,
            ground_temp_c=0.5,
            threshold_c=1.0,
            data_source="recomputed",
            actions_done=0,
            actions_total=0,
        ),
    ]
    r1 = compute_crop_suggestions(
        household_crops=["potato", "mustard", "wheat", "mystery_bean"],
        nights=nights,
        config=config,
        catalog=catalog,
    )
    r2 = compute_crop_suggestions(
        household_crops=["potato", "mustard", "wheat", "mystery_bean"],
        nights=nights,
        config=config,
        catalog=catalog,
    )
    assert r1 == r2
    assert r1.disclaimer == SUGGESTIONS_DISCLAIMER
    # Potato (sensitive, <=1.0) hit 2 nights; mustard (moderate, <=0.0) hit 1 night; wheat 0
    assert [e.id for e in r1.exposed[:3]] == ["potato", "mustard", "wheat"]
    assert r1.exposed[0].nights_at_or_below_threshold == 2
    assert r1.exposed[1].nights_at_or_below_threshold == 1
    assert r1.exposed[2].nights_at_or_below_threshold == 0
    # Unknown crop gets friendly generic unreviewed entry (E68)
    unknown = [e for e in r1.exposed if e.frost_class == "unknown"]
    assert len(unknown) == 1
    assert unknown[0].source == "unreviewed"


def test_suggestions_route_and_advisor_shortlist_integration() -> None:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    clock = _FixedClock(now)
    store = MemoryStore()
    anchor = night_anchor_date(now)
    api.configure_dependencies(
        store=store,
        weather_live=_BulkColdWeatherFake(anchor, now),
        clock=clock,
    )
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

    resp = api.handler(
        _make_event("GET", f"/households/{hh_id}/suggestions"),
        _FakeLambdaContext(),
    )
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert len(body["exposed"]) >= 1
    assert len(body["consider"]) >= 1
    assert body["disclaimer"] == SUGGESTIONS_DISCLAIMER
    assert "not sensor readings" in body["basis"].lower()
    # Hardier shortlist must contain wheat (hardy)
    assert any(c["id"] == "wheat" for c in body["consider"])

    # Advisor context receives the crop shortlist and answers "what should I grow instead?"
    adv = api.handler(
        _make_event(
            "POST",
            "/advisor/context",
            body={
                "household_id": hh_id,
                "question": "What should I grow instead?",
                "lang": "en",
            },
        ),
        _FakeLambdaContext(),
    )
    assert adv["statusCode"] == 200
    adv_body = json.loads(adv["body"])
    assert "Wheat (hardy)" in adv_body["system_prompt"]
    assert "Wheat (hardy)" in adv_body["rules_answer"]
    assert "KVK" in adv_body["rules_answer"]
