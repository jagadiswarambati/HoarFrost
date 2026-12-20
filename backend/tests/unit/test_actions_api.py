"""Handler tests for POST /actions/{id}/{action_id}/confirm and concurrency (L8, E28)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from typing import Any

from hoarfrost.adapters.audio_cache import AudioCache, MemoryAudioStore
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.domain.models import HourlyPoint
from hoarfrost.domain.timeutil import IST, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-l8"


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
                temp_2m_c=3.0,
                dew_point_c=-0.5,
                cloud_cover_pct=0.0,
                wind_ms=0.5,
            )
            for i in range(9)
        )
        return WeatherResult(points=points, source="live", fetched_at=start - timedelta(hours=6))


class _FakeSynth:
    def synthesize(self, text: str, lang: str = "hi-IN") -> bytes:
        _ = (text, lang)
        return b"ID3-fake"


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
            "requestId": "req-l8",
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


def _create_hh() -> str:
    res = api.handler(
        _event(
            "POST",
            "/households",
            json.dumps(
                {
                    "first_name": "Ramesh",
                    "language": "hi-IN",
                    "lat": 31.1,
                    "lon": 77.26,
                    "crops": ["sensitive"],
                    "animals": ["calf"],
                    "heater_type": "charcoal",
                    "field_position": "low_lying",
                }
            ),
        ),
        _DummyContext(),  # type: ignore[arg-type]
    )
    return str(json.loads(res["body"])["household_id"])


def _setup() -> tuple[str, str, list[str]]:
    store = MemoryStore()
    audio = AudioCache(synthesizer=_FakeSynth(), object_store=MemoryAudioStore())
    api.configure_dependencies(
        store=store,
        weather_live=_ColdWeather(),
        audio_cache=audio,
        clock=_FakeClock(datetime(2026, 12, 20, 16, 0, tzinfo=IST)),
    )
    hh_a = _create_hh()
    hh_b = _create_hh()
    call_res = api.handler(
        _event("POST", f"/calls/{hh_a}/run", json.dumps({"kind": "4pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    action_ids = [str(a["action_id"]) for a in json.loads(call_res["body"])["actions"]]
    return hh_a, hh_b, action_ids


def test_confirm_done_repeat_conflict_unknown_and_cross_household() -> None:
    hh_a, hh_b, action_ids = _setup()
    act0, act1 = action_ids[0], action_ids[1]

    r1 = api.handler(
        _event("POST", f"/actions/{hh_a}/{act0}/confirm", json.dumps({"status": "done"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r1["statusCode"] == 200
    b1 = json.loads(r1["body"])
    assert b1["status"] == "done"
    assert b1["changed"] is True
    total = len(action_ids)
    assert total == 5
    assert b1["summary"] == {"total": total, "done": 1, "skipped": 0, "pending": total - 1}

    # Repeat same status -> 200 no-op
    r2 = api.handler(
        _event("POST", f"/actions/{hh_a}/{act0}/confirm", json.dumps({"status": "done"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r2["statusCode"] == 200
    b2 = json.loads(r2["body"])
    assert b2["status"] == "done"
    assert b2["changed"] is False

    # Reversal done -> skipped -> 409 invalid_transition
    r_conflict = api.handler(
        _event("POST", f"/actions/{hh_a}/{act0}/confirm", json.dumps({"status": "skipped"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r_conflict["statusCode"] == 409
    assert json.loads(r_conflict["body"])["error"]["code"] == "invalid_transition"

    # Unknown action -> 404
    r_missing = api.handler(
        _event("POST", f"/actions/{hh_a}/unknown_act/confirm", json.dumps({"status": "done"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r_missing["statusCode"] == 404

    # Another household's action -> 404
    r_other = api.handler(
        _event("POST", f"/actions/{hh_b}/{act0}/confirm", json.dumps({"status": "done"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r_other["statusCode"] == 404

    # Skip second action -> GET /tonight and POST /calls/run reflect updated statuses + summary
    r_skip = api.handler(
        _event("POST", f"/actions/{hh_a}/{act1}/confirm", json.dumps({"status": "skipped"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r_skip["statusCode"] == 200
    assert json.loads(r_skip["body"])["summary"] == {
        "total": total,
        "done": 1,
        "skipped": 1,
        "pending": total - 2,
    }

    tonight = json.loads(
        api.handler(_event("GET", f"/tonight/{hh_a}"), _DummyContext())["body"]  # type: ignore[arg-type]
    )
    assert tonight["action_statuses"][act0] == "done"
    assert tonight["action_statuses"][act1] == "skipped"
    assert tonight["action_summary"] == {
        "total": total,
        "done": 1,
        "skipped": 1,
        "pending": total - 2,
    }

    call_again = json.loads(
        api.handler(
            _event("POST", f"/calls/{hh_a}/run", json.dumps({"kind": "4pm"})),
            _DummyContext(),  # type: ignore[arg-type]
        )["body"]
    )
    assert call_again["action_summary"] == {
        "total": total,
        "done": 1,
        "skipped": 1,
        "pending": total - 2,
    }


def test_concurrent_confirms_return_consistent_result() -> None:
    hh_a, _hh_b, action_ids = _setup()
    act0 = action_ids[0]

    def send(status: str) -> int:
        res = api.handler(
            _event("POST", f"/actions/{hh_a}/{act0}/confirm", json.dumps({"status": status})),
            _DummyContext(),  # type: ignore[arg-type]
        )
        return int(res["statusCode"])

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(send, ["done", "skipped"]))
    # Exactly one succeeds (200) and the conflicting one gets 409
    assert codes == [200, 409]
