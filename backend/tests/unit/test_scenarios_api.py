"""Handler tests for GET /scenarios and per-request replay mode (L9, E7, H-3)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from hoarfrost.adapters.audio_cache import AudioCache, MemoryAudioStore
from hoarfrost.adapters.memory_store import MemoryStore
from hoarfrost.adapters.replay import ReplayProvider
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint
from hoarfrost.domain.risk import assess_night
from hoarfrost.domain.timeutil import IST, night_window
from hoarfrost.handlers import api
from hoarfrost.ports.weather import WeatherResult

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


class _DummyContext:
    function_name = "hoarfrost-api-test"
    memory_limit_in_mb = 512
    invoked_function_arn = "arn:aws:lambda:ap-south-1:000000000000:function:hoarfrost-api-test"
    aws_request_id = "test-req-l9"


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class _CountingWarmWeather:
    """Live weather fake that returns LOW risk and counts calls."""

    def __init__(self) -> None:
        self.calls = 0

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        _ = (lat, lon)
        self.calls += 1
        start, _ = night_window(anchor_date)
        points = tuple(
            HourlyPoint(
                time=start + timedelta(hours=i),
                temp_2m_c=14.0,
                dew_point_c=6.0,
                cloud_cover_pct=80.0,
                wind_ms=3.5,
            )
            for i in range(9)
        )
        return WeatherResult(points=points, source="live", fetched_at=start - timedelta(hours=6))


class _FakeSynth:
    def synthesize(self, text: str, lang: str = "hi-IN") -> bytes:
        _ = (text, lang)
        return b"ID3-fake"


def _event(
    method: str,
    path: str,
    body: str | None = None,
    query: dict[str, str] | None = None,
) -> dict[str, Any]:
    qs = ""
    if query:
        qs = "&".join(f"{k}={v}" for k, v in query.items())
    ev: dict[str, Any] = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": qs,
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
            "requestId": "req-l9",
            "routeKey": "$default",
            "stage": "$default",
            "time": "20/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797760800000,
        },
        "isBase64Encoded": False,
    }
    if query is not None:
        ev["queryStringParameters"] = query
    if body is not None:
        ev["body"] = body
    return ev


def _setup() -> tuple[MemoryStore, _CountingWarmWeather, str]:
    now = datetime(2026, 12, 20, 16, 0, tzinfo=IST)
    store = MemoryStore()
    weather = _CountingWarmWeather()
    audio = AudioCache(
        synthesizer=_FakeSynth(),
        object_store=MemoryAudioStore(),
        voice_id="Kajal",
        engine="neural",
    )
    api.configure_dependencies(
        store=store,
        weather_live=weather,
        audio_cache=audio,
        clock=_FakeClock(now),
        fixtures_dir=FIXTURES_DIR,
    )
    profile = {
        "first_name": "Ramesh",
        "language": "hi-IN",
        "lat": 28.30,
        "lon": 74.96,
        "crops": ["sensitive"],
        "animals": ["calf"],
        "heater_type": "charcoal",
        "field_position": "low_lying",
    }
    resp = api.handler(_event("POST", "/households", json.dumps(profile)), _DummyContext())  # type: ignore[arg-type]
    assert resp["statusCode"] == 201
    hh_id = str(json.loads(resp["body"])["household_id"])
    return store, weather, hh_id


def test_list_scenarios_and_wrong_method() -> None:
    _setup()
    resp = api.handler(_event("GET", "/scenarios"), _DummyContext())  # type: ignore[arg-type]
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    scenarios = body["scenarios"]
    assert len(scenarios) >= 1
    first = scenarios[0]
    assert first["id"] == "sample_cold"
    for field in ("id", "label", "place", "night_date", "source_url"):
        assert first.get(field)

    bad = api.handler(_event("POST", "/scenarios"), _DummyContext())  # type: ignore[arg-type]
    assert bad["statusCode"] == 405
    assert set(json.loads(bad["body"]).keys()) == {"error"}


def test_tonight_replay_matches_fixture_and_does_not_leak_to_live() -> None:
    _, weather, hh_id = _setup()

    # Expected assessment directly from the fixture
    fixture_res = ReplayProvider("sample_cold", FIXTURES_DIR).get_window(
        28.3, 74.96, date(2026, 12, 20)
    )
    expected = assess_night(
        fixture_res.points,
        anchor_date=date(2026, 12, 20),
        crops=[CropClass.SENSITIVE],
        config=load_thresholds(),
        field_position=FieldPosition.LOW_LYING,
    )

    # 1. Replay request never hits live weather
    r_replay = api.handler(
        _event("GET", f"/tonight/{hh_id}", query={"scenario": "sample_cold"}),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r_replay["statusCode"] == 200
    assert weather.calls == 0
    replay_body = json.loads(r_replay["body"])
    assert replay_body["data_source"] == "replay"
    assert replay_body["scenario"]["id"] == "sample_cold"
    assert replay_body["assessment"]["level"] == "HIGH"
    assert replay_body["assessment"]["t_ground_c"] == expected.t_ground_c
    assert replay_body["assessment"]["t_2m_c"] == expected.t_2m_c
    assert any("Replay of a recorded night:" in w for w in replay_body["warnings"])

    # 2. Next request without scenario MUST be live (no global state leak)
    r_live = api.handler(_event("GET", f"/tonight/{hh_id}"), _DummyContext())  # type: ignore[arg-type]
    assert r_live["statusCode"] == 200
    assert weather.calls == 1
    live_body = json.loads(r_live["body"])
    assert live_body["data_source"] == "live"
    assert live_body["scenario"] is None
    assert live_body["assessment"]["level"] == "LOW"


def test_tonight_unknown_or_empty_scenario_returns_404_without_live_fallback() -> None:
    _, weather, hh_id = _setup()

    for bad_scenario in ("does_not_exist", "", "../secret"):
        resp = api.handler(
            _event("GET", f"/tonight/{hh_id}", query={"scenario": bad_scenario}),
            _DummyContext(),  # type: ignore[arg-type]
        )
        assert resp["statusCode"] == 404
        body = json.loads(resp["body"])
        assert body["error"]["code"] == "not_found"
    assert weather.calls == 0


def test_call_replay_is_isolated_from_live_and_idempotent() -> None:
    _, weather, hh_id = _setup()

    # Unknown scenario returns 404 without calling live weather
    bad = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm", "scenario": "nope"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert bad["statusCode"] == 404
    assert weather.calls == 0

    # Replay call returns data_source="replay", scenario metadata, HIGH actions
    r1 = api.handler(
        _event(
            "POST",
            f"/calls/{hh_id}/run",
            json.dumps({"kind": "4pm", "scenario": "sample_cold"}),
        ),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r1["statusCode"] == 200
    assert weather.calls == 0
    c1 = json.loads(r1["body"])
    assert c1["data_source"] == "replay"
    assert c1["scenario"]["id"] == "sample_cold"
    assert len(c1["actions"]) >= 1
    assert c1["actions"][0]["action_id"].startswith("replay_sample_cold_")

    # Repeat replay call is idempotent
    r2 = api.handler(
        _event(
            "POST",
            f"/calls/{hh_id}/run",
            json.dumps({"kind": "4pm", "scenario": "sample_cold"}),
        ),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert r2["statusCode"] == 200
    assert json.loads(r2["body"])["call_id"] == c1["call_id"]

    # Confirming a replay action works without leaking into live call
    replay_act_id = c1["actions"][0]["action_id"]
    rc = api.handler(
        _event(
            "POST",
            f"/actions/{hh_id}/{replay_act_id}/confirm",
            json.dumps({"status": "done"}),
        ),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert rc["statusCode"] == 200
    assert json.loads(rc["body"])["status"] == "done"

    # Live call for the same household & kind is completely separate (LOW, live)
    rl = api.handler(
        _event("POST", f"/calls/{hh_id}/run", json.dumps({"kind": "4pm"})),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert rl["statusCode"] == 200
    assert weather.calls == 1
    cl = json.loads(rl["body"])
    assert cl["data_source"] == "live"
    assert cl["scenario"] is None
    assert cl["call_id"] != c1["call_id"]
    assert cl["actions"] == []


def test_replay_8pm_returns_frost_livestock_and_heater_modules() -> None:
    _, weather, hh_id = _setup()
    resp = api.handler(
        _event("GET", f"/tonight/{hh_id}", query={"scenario": "sample_cold", "kind": "8pm"}),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert resp["statusCode"] == 200
    assert weather.calls == 0
    body = json.loads(resp["body"])
    assert [m["name"] for m in body["modules"]] == ["frost", "livestock", "heater"]

    bad_kind = api.handler(
        _event("GET", f"/tonight/{hh_id}", query={"kind": "noon"}),
        _DummyContext(),  # type: ignore[arg-type]
    )
    assert bad_kind["statusCode"] == 400
