"""Handler tests for POST /calls/{id}/run (idempotency, fallback, actions, URL regen; L6)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from typing import Any

from hoarfrost.adapters.audio_cache import AudioCache, MemoryAudioStore
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.domain.households import DAILY_CAPS
from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import IST, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-l6"


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class _ColdWeather:
    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon)
        start, _ = night_window(anchor_date)
        points = tuple(
            HourlyPoint(
                time=start + timedelta(hours=i),
                temp_2m_c=3.2,
                dew_point_c=-0.5,
                cloud_cover_pct=0.0,
                wind_ms=0.5,
            )
            for i in range(9)
        )
        return WeatherResult(points=points, source="live", fetched_at=start - timedelta(hours=6))


class _CountingSynth:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def synthesize(self, text: str, lang: str = "hi-IN") -> bytes:
        _ = (text, lang)
        self.calls += 1
        if self.fail:
            raise ValueError("polly unavailable")
        return b"ID3-fake-mp3"


def _event(method: str, path: str, body: str | None = None) -> dict[str, Any]:
    ev: dict[str, Any] = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": "application/json"},
        "requestContext": {
            "accountId": "000000000000",
            "apiId": "test-api",
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
            "requestId": "req-l6",
            "routeKey": "$default",
            "stage": "$default",
            "time": "20/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797760800000,
        },
        "isBase64Encoded": False,
    }
    if body is not None:
        ev["body"] = body
    return ev


def _setup(*, fail_polly: bool = False) -> tuple[MemoryStore, _CountingSynth, str]:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    store = MemoryStore()
    synth = _CountingSynth(fail=fail_polly)
    audio_cache = AudioCache(synthesizer=synth, object_store=MemoryAudioStore())
    api.configure_dependencies(
        store=store,
        weather_live=_ColdWeather(),
        audio_cache=audio_cache,
        clock=_FakeClock(now),
    )
    res_create = api.handler(
        _event(
            "POST",
            "/households",
            json.dumps(
                {
                    "first_name": "रमेश",
                    "language": "hi-IN",
                    "lat": 28.3,
                    "lon": 74.96,
                    "crops": ["sensitive"],
                    "animals": ["calf"],
                    "heater_type": "charcoal",
                    "field_position": "low_lying",
                }
            ),
        ),
        _DummyContext(),  # type: ignore[arg-type]
    )
    hh_id = json.loads(res_create["body"])["household_id"]
    return store, synth, hh_id


def test_call_run_stores_key_regenerates_url_creates_actions_and_is_idempotent() -> None:
    store, synth, hh_id = _setup()
    res1 = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res1["statusCode"] == 200
    b1 = json.loads(res1["body"])
    assert b1["simulated"] is True
    assert b1["audio_status"] == "ready"
    assert b1["audio_url"]
    assert any("\u0900" <= ch <= "\u097f" for ch in b1["text_hi"])
    assert b1["text_en"]
    assert len(b1["actions"]) == 5  # 2 frost + 3 livestock for Ramesh at 4pm (L10)
    assert synth.calls == 1

    # Stored item holds audio_key only, NEVER audio_url (RULES.md S-5, E21)
    raw_call = store.raw_item(f"HH#{hh_id}", "CALL#2026-12-20#4pm")
    assert raw_call is not None
    assert "audio_key" in raw_call["payload"]
    assert "audio_url" not in raw_call["payload"]

    # Pending ACTION items created for L8
    for act in b1["actions"]:
        raw_act = store.raw_item(f"HH#{hh_id}", f"ACT#2026-12-20#{act['action_id']}")
        assert raw_act is not None
        assert raw_act["payload"]["status"] == "pending"

    # Re-run returns same call_id, skips synthesis, and regenerates presigned URL
    res2 = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res2["statusCode"] == 200
    b2 = json.loads(res2["body"])
    assert b2["call_id"] == b1["call_id"]
    assert b2["audio_url"] != b1["audio_url"]
    assert synth.calls == 1


def test_call_run_polly_failure_keeps_transcript_and_marks_unavailable() -> None:
    _store, synth, hh_id = _setup(fail_polly=True)
    res = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert res["statusCode"] == 200
    body = json.loads(res["body"])
    assert body["audio_status"] == "unavailable"
    assert body["audio_url"] is None
    assert body["text_hi"]
    assert body["text_en"]
    assert body["simulated"] is True
    assert synth.calls == 1


def test_call_run_idempotent_under_concurrent_calls() -> None:
    _store, _synth, hh_id = _setup()

    def invoke(_: int) -> str:
        res = api.handler(
            _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm"})),
            _DummyContext(),  # type: ignore[arg-type]
        )
        assert res["statusCode"] == 200
        return str(json.loads(res["body"])["call_id"])

    with ThreadPoolExecutor(max_workers=5) as pool:
        call_ids = list(pool.map(invoke, range(5)))
    assert len(set(call_ids)) == 1


def test_call_run_respects_daily_cap_and_rejects_bad_kind() -> None:
    store, _synth, hh_id = _setup()
    bad = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "9pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert bad["statusCode"] == 400

    # Simulate exhausted daily counter (E16)
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    for _ in range(DAILY_CAPS["calls"]):
        store.increment_daily_counter(
            hh_id,
            "20261220",
            "calls",
            limit=DAILY_CAPS["calls"],
            ttl=int(now.timestamp()) + 86400,
            now=now,
        )
    capped = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "8pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert capped["statusCode"] == 429
    assert json.loads(capped["body"])["error"]["code"] == "rate_limited"
