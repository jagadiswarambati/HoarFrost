"""Thin HTTP API Lambda handler (L1 health + L5 households and tonight assessment)."""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from aws_lambda_powertools import Logger, Metrics
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response, content_types
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.event_handler.openapi.exceptions import RequestValidationError
from aws_lambda_powertools.metrics import MetricUnit
from aws_lambda_powertools.utilities.typing import LambdaContext
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import BaseModel, ConfigDict, ValidationError

from hoarfrost import __version__
from hoarfrost.adapters.audio_cache import AudioCache, S3AudioStore
from hoarfrost.adapters.caching_weather import CachingProvider
from hoarfrost.adapters.dynamo_store import DynamoStore, StoreWeatherCache
from hoarfrost.adapters.open_meteo import OpenMeteoProvider
from hoarfrost.adapters.polly import (
    DEFAULT_ENGINE,
    DEFAULT_MAX_TEXT_CHARS,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_VOICE_ID,
    PollySynthesizer,
)
from hoarfrost.adapters.replay import (
    ReplayMetadata,
    ReplayProvider,
    list_replay_scenarios,
    load_replay_metadata,
)
from hoarfrost.domain.actions import (
    ActionStatus,
    ActionSummary,
    InvalidTransition,
    summarize_actions,
    transition_action,
)
from hoarfrost.domain.advice import (
    ActionItem,
    HouseholdContext,
    load_advice,
    render_call,
)
from hoarfrost.domain.analytics import (
    MonthlyFrostStat,
    aggregate_analytics,
    group_points_by_ist_anchor,
    month_date_bounds,
    month_keys_ending_at,
    parse_analytics_months,
)
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.crops import compute_crop_suggestions, load_crops
from hoarfrost.domain.errors import NotFound, UpstreamUnavailable
from hoarfrost.domain.history import (
    HistoryResponse,
    build_history_response,
    history_anchor_dates,
    parse_history_days,
)
from hoarfrost.domain.households import (
    DAILY_CAPS,
    MAX_BODY_BYTES,
    HouseholdCreateRequest,
    HouseholdProfile,
    hash_household_ref,
    parse_household_id,
)
from hoarfrost.domain.models import Assessment, HourlyPoint, RiskLevel
from hoarfrost.domain.modules import ModuleInput, ModuleResult, evaluate_modules, min_window_t2m_c
from hoarfrost.domain.risk import RULES_VERSION, assess_night
from hoarfrost.domain.timeutil import IST, night_anchor_date, night_window
from hoarfrost.domain.verify import (
    build_deterministic_fallback,
    build_facts,
    classify_intent,
    extract_allowed_numbers,
    sanitize_question,
    verify_model_output,
)
from hoarfrost.ports.clock import Clock
from hoarfrost.ports.store import AlreadyExists, RateLimitExceeded, Store
from hoarfrost.ports.weather import CACHE_TTL, CacheEntry, WeatherProvider, WeatherResult
from hoarfrost.prompts.advisor_v1 import (
    MAX_TOKENS as ADVISOR_MAX_TOKENS,
)
from hoarfrost.prompts.advisor_v1 import (
    PROMPT_VERSION as ADVISOR_PROMPT_VERSION,
)
from hoarfrost.prompts.advisor_v1 import (
    build_system_prompt,
    build_user_message,
)

logger = Logger(service="hoarfrost")
metrics = Metrics(namespace="Hoarfrost", service="hoarfrost")
app = APIGatewayHttpResolver(enable_validation=True)

HOUSEHOLD_TTL = timedelta(days=14)
ASSESSMENT_TTL = timedelta(days=7)
CALL_TTL = timedelta(days=7)
ACTION_TTL = timedelta(days=7)
COUNTER_TTL = timedelta(days=2)
ADVISOR_CTX_TTL = timedelta(minutes=15)

ALLOWED_METHODS_BY_PATH: dict[str, frozenset[str]] = {
    "/health": frozenset({"GET"}),
    "/scenarios": frozenset({"GET"}),
    "/households": frozenset({"POST"}),
    "/households/{id}": frozenset({"GET"}),
    "/households/{id}/history": frozenset({"GET"}),
    "/households/{id}/suggestions": frozenset({"GET"}),
    "/households/{id}/analytics": frozenset({"GET"}),
    "/tonight/{id}": frozenset({"GET"}),
    "/calls/{id}/run": frozenset({"POST"}),
    "/actions/{id}/{action_id}/confirm": frozenset({"POST"}),
    "/advisor/context": frozenset({"POST"}),
    "/advisor/verify": frozenset({"POST"}),
}


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


_CLOCK: Clock = _SystemClock()
_STORE: Store | None = None
_WEATHER_LIVE: WeatherProvider | None = None
_AUDIO_CACHE: AudioCache | None = None
_FIXTURES_DIR: Path | None = None


def configure_dependencies(
    *,
    store: Store | None = None,
    weather_live: WeatherProvider | None = None,
    audio_cache: AudioCache | None = None,
    clock: Clock | None = None,
    fixtures_dir: Path | None = None,
) -> None:
    """Inject dependencies for offline handler tests."""
    global _STORE, _WEATHER_LIVE, _AUDIO_CACHE, _CLOCK, _FIXTURES_DIR
    if store is not None:
        _STORE = store
    if weather_live is not None:
        _WEATHER_LIVE = weather_live
    if audio_cache is not None:
        _AUDIO_CACHE = audio_cache
    if clock is not None:
        _CLOCK = clock
    if fixtures_dir is not None:
        _FIXTURES_DIR = fixtures_dir


def _get_store() -> Store:
    global _STORE
    if _STORE is None:
        table_name = os.environ["TABLE_NAME"]
        _STORE = DynamoStore(table_name)
    return _STORE


def _get_weather_live() -> WeatherProvider:
    global _WEATHER_LIVE
    if _WEATHER_LIVE is None:
        _WEATHER_LIVE = OpenMeteoProvider(clock=_CLOCK)
    return _WEATHER_LIVE


def _get_audio_cache() -> AudioCache:
    global _AUDIO_CACHE
    if _AUDIO_CACHE is None:
        voice_id = os.environ.get("POLLY_VOICE_ID", DEFAULT_VOICE_ID)
        engine = os.environ.get("POLLY_ENGINE", DEFAULT_ENGINE)
        max_chars = int(os.environ.get("MAX_TEXT_CHARS", str(DEFAULT_MAX_TEXT_CHARS)))
        timeout = float(os.environ.get("POLLY_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
        bucket_name = os.environ["BUCKET_NAME"]
        _AUDIO_CACHE = AudioCache(
            synthesizer=PollySynthesizer(
                voice_id=voice_id,
                engine=engine,
                max_text_chars=max_chars,
                timeout_seconds=timeout,
            ),
            object_store=S3AudioStore(bucket_name),
            voice_id=voice_id,
            engine=engine,
        )
    return _AUDIO_CACHE


class CallRunRequest(BaseModel):
    """Validated POST /calls/{household_id}/run body."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["4pm", "8pm"]
    scenario: str | None = None


class ScenarioInfo(BaseModel):
    """Public metadata for a replay weather fixture (H-3, E7)."""

    model_config = ConfigDict(frozen=True)

    id: str
    label: str
    place: str
    night_date: str
    source_url: str


class ScenariosResponse(BaseModel):
    """Response payload for GET /scenarios."""

    model_config = ConfigDict(frozen=True)

    scenarios: list[ScenarioInfo]


class ActionConfirmRequest(BaseModel):
    """Validated POST /actions/{household_id}/{action_id}/confirm body."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["done", "skipped"]


class AdvisorContextRequest(BaseModel):
    """Validated POST /advisor/context body (F4, FR-6, L-3)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    household_id: str
    question: str
    lang: Literal["en", "hi"] = "en"
    scenario: str | None = None


class AdvisorVerifyRequest(BaseModel):
    """Validated POST /advisor/verify body (F4, FR-6, L-2)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    household_id: str
    context_id: str
    model_output: str


class HealthResponse(BaseModel):
    """Liveness response payload for GET /health."""

    model_config = ConfigDict(frozen=True)

    status: str
    version: str
    region: str


class HouseholdCreatedResponse(BaseModel):
    """Response payload for POST /households."""

    model_config = ConfigDict(frozen=True)

    household_id: str


class AdviceSummary(BaseModel):
    """Rendered call advice snapshot returned by GET /tonight/{id}."""

    model_config = ConfigDict(frozen=True)

    text_hi: str
    text_en: str
    actions: list[ActionItem]
    numbers_used: list[int]
    cold_risk: bool
    hindi_reviewed: bool
    simulated: bool


class TonightResponse(BaseModel):
    """Response payload for GET /tonight/{id} (RULES.md section 8)."""

    model_config = ConfigDict(frozen=True)

    household_id: str
    anchor_date: str
    data_source: str
    generated_at: str
    model_version: str
    params_version: str
    window_start: str
    window_end: str
    assessment: Assessment
    advice: AdviceSummary
    warnings: list[str]
    inputs: list[dict[str, Any]]
    action_statuses: dict[str, str] = {}
    action_summary: ActionSummary = ActionSummary(total=0, done=0, skipped=0, pending=0)
    scenario: ScenarioInfo | None = None
    modules: list[ModuleResult] = []


def _request_id() -> str:
    try:
        event = app.current_event
    except (AttributeError, KeyError):
        return "unknown"
    raw = event.raw_event if event is not None else {}
    req_ctx = raw.get("requestContext") if isinstance(raw, dict) else None
    if isinstance(req_ctx, dict):
        req_id = req_ctx.get("requestId")
        if isinstance(req_id, str) and req_id:
            return req_id
    return "unknown"


def _normalized_path() -> str:
    try:
        event = app.current_event
    except (AttributeError, KeyError):
        return ""
    raw = event.raw_event if event is not None else {}
    if not isinstance(raw, dict):
        return ""
    path = raw.get("rawPath") or ""
    req_ctx = raw.get("requestContext") or {}
    stage = req_ctx.get("stage") if isinstance(req_ctx, dict) else None
    if isinstance(stage, str) and stage and stage != "$default":
        prefix = f"/{stage}"
        if path.startswith(prefix + "/"):
            return str(path[len(prefix) :])
        if path == prefix:
            return "/"
    return str(path)


def _match_allowed_methods(path: str) -> frozenset[str] | None:
    if path in ALLOWED_METHODS_BY_PATH:
        return ALLOWED_METHODS_BY_PATH[path]
    parts = [p for p in path.split("/") if p]
    if len(parts) == 2 and parts[0] in {"households", "tonight"}:
        return ALLOWED_METHODS_BY_PATH.get(f"/{parts[0]}/{{id}}")
    if len(parts) == 3 and parts[0] == "households" and parts[2] == "history":
        return ALLOWED_METHODS_BY_PATH.get("/households/{id}/history")
    if len(parts) == 3 and parts[0] == "households" and parts[2] == "suggestions":
        return ALLOWED_METHODS_BY_PATH.get("/households/{id}/suggestions")
    if len(parts) == 3 and parts[0] == "households" and parts[2] == "analytics":
        return ALLOWED_METHODS_BY_PATH.get("/households/{id}/analytics")
    if len(parts) == 3 and parts[0] == "calls" and parts[2] == "run":
        return ALLOWED_METHODS_BY_PATH.get("/calls/{id}/run")
    if len(parts) == 4 and parts[0] == "actions" and parts[3] == "confirm":
        return ALLOWED_METHODS_BY_PATH.get("/actions/{id}/{action_id}/confirm")
    if len(parts) == 2 and parts[0] == "advisor" and parts[1] in {"context", "verify"}:
        return ALLOWED_METHODS_BY_PATH.get(f"/advisor/{parts[1]}")
    return None


def _error_response(
    status_code: int, code: str, message: str, *, allow: str | None = None
) -> Response[dict[str, Any]]:
    headers: dict[str, str] = {}
    if allow:
        headers["Allow"] = allow
    return Response(
        status_code=status_code,
        content_type=content_types.APPLICATION_JSON,
        headers=headers,
        body={"error": {"code": code, "message": message, "request_id": _request_id()}},
    )


def _json_response(status_code: int, body: dict[str, Any]) -> Response[dict[str, Any]]:
    return Response(
        status_code=status_code,
        content_type=content_types.APPLICATION_JSON,
        body=body,
    )


def _http_method() -> str:
    try:
        event = app.current_event
    except (AttributeError, KeyError):
        return ""
    raw = event.raw_event if event is not None else {}
    req_ctx = raw.get("requestContext") if isinstance(raw, dict) else None
    http = req_ctx.get("http") if isinstance(req_ctx, dict) else None
    method = http.get("method") if isinstance(http, dict) else ""
    return str(method).upper()


@app.not_found
def handle_not_found(exc: NotFoundError) -> Response[dict[str, Any]]:
    """Return 204 for CORS preflight OPTIONS, 405 for wrong method, else 404 (E14, E17)."""
    _ = exc
    allowed = _match_allowed_methods(_normalized_path())
    if allowed:
        if _http_method() == "OPTIONS":
            return Response(
                status_code=204,
                content_type=content_types.APPLICATION_JSON,
                body=None,
            )
        return _error_response(
            405,
            "invalid_input",
            "HTTP method is not allowed for this route.",
            allow=", ".join(sorted(allowed)),
        )
    return _error_response(404, "not_found", "The requested resource was not found.")


@app.exception_handler(RequestValidationError)  # type: ignore[untyped-decorator]
def handle_validation_error(exc: RequestValidationError) -> Response[dict[str, Any]]:
    """Map Powertools request validation errors to RULES.md 400 error model."""
    _ = exc
    return _error_response(400, "invalid_input", "Request payload failed validation.")


@app.exception_handler(Exception)  # type: ignore[untyped-decorator]
def handle_unexpected_error(exc: Exception) -> Response[dict[str, Any]]:
    """Catch unexpected errors without exposing internal details (E20)."""
    logger.exception(
        "Unhandled exception",
        extra={"exc_type": type(exc).__name__, "request_id": _request_id()},
    )
    return _error_response(500, "internal", "An unexpected error occurred.")


def _to_scenario_info(meta: ReplayMetadata) -> ScenarioInfo:
    return ScenarioInfo(
        id=meta.id,
        label=meta.label,
        place=meta.location,
        night_date=meta.night_date.isoformat(),
        source_url=meta.source_url,
    )


def _load_replay(raw_scenario: str, lat: float, lon: float) -> tuple[ReplayMetadata, WeatherResult]:
    scenario_id = raw_scenario.strip()
    if not scenario_id:
        raise NotFound("Empty replay scenario id.")
    meta = load_replay_metadata(scenario_id, _FIXTURES_DIR)
    result = ReplayProvider(scenario_id, _FIXTURES_DIR).get_window(lat, lon, meta.night_date)
    return meta, result


@app.get("/health")
def health() -> HealthResponse:
    """Return service liveness, version, and AWS region."""
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "unknown"
    return HealthResponse(status="ok", version=__version__, region=region)


@app.get("/scenarios")
def list_scenarios() -> ScenariosResponse:
    """List available replay weather fixtures (id, label, place, night_date)."""
    scenarios = [_to_scenario_info(meta) for meta in list_replay_scenarios(_FIXTURES_DIR)]
    return ScenariosResponse(scenarios=scenarios)


@app.post("/households")
def create_household() -> Response[dict[str, Any]]:
    """Create a data-minimised household profile (256 KB cap, strict Pydantic validation)."""
    raw_body = app.current_event.decoded_body or ""
    if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
        return _error_response(400, "invalid_input", "Request body exceeds 256 KB limit.")
    if not raw_body.strip():
        return _error_response(400, "invalid_input", "Request body must not be empty.")
    try:
        data = json.loads(raw_body)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        req = HouseholdCreateRequest.model_validate(data)
    except (json.JSONDecodeError, ValidationError, ValueError):
        return _error_response(400, "invalid_input", "Invalid household profile payload.")

    now = _CLOCK.now()
    hh_id = str(uuid4())
    profile = HouseholdProfile(
        household_id=hh_id,
        first_name=req.first_name,
        language=req.language,
        lat_rounded=req.lat,
        lon_rounded=req.lon,
        crops=req.crops,
        animals=req.animals,
        heater_type=req.heater_type,
        field_position=req.field_position,
        group=req.group,
        created_at=now,
        ttl=int((now + HOUSEHOLD_TTL).timestamp()),
    )
    try:
        _get_store().create_household(profile)
    except AlreadyExists:
        return _error_response(409, "invalid_input", "Household already exists.")

    logger.info(
        "Household created",
        extra={"request_id": _request_id(), "hh_ref": hash_household_ref(hh_id)},
    )
    return _json_response(201, HouseholdCreatedResponse(household_id=hh_id).model_dump())


@app.get("/households/<household_id>")
def get_household(household_id: str) -> Response[dict[str, Any]]:
    """Fetch a household profile by UUID4 (400 malformed, 404 unknown/expired)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    profile = _get_store().get_household(hh_id, now=_CLOCK.now())
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    logger.info(
        "Household fetched",
        extra={"request_id": _request_id(), "hh_ref": hash_household_ref(hh_id)},
    )
    return _json_response(200, profile.model_dump(mode="json"))


def _slice_window_points(points: tuple[HourlyPoint, ...], anchor: date) -> tuple[HourlyPoint, ...]:
    win_start, win_end = night_window(anchor)
    return tuple(p for p in points if win_start <= p.time.astimezone(IST) < win_end)


def _compute_history(
    profile: HouseholdProfile,
    store: Store,
    now: datetime,
    days: int,
) -> tuple[HistoryResponse, bool]:
    hh_id = profile.household_id
    anchor_dates = history_anchor_dates(night_anchor_date(now), days)
    stored_assessments: dict[date, dict[str, Any]] = {}
    actions_by_date: dict[date, list[dict[str, Any]]] = {}
    weather_by_date: dict[date, tuple[HourlyPoint, ...]] = {}
    missing_weather_dates: list[date] = []

    weather_cache = StoreWeatherCache(store, _CLOCK)
    r_lat = round(profile.lat_rounded, 2)
    r_lon = round(profile.lon_rounded, 2)

    for anchor in anchor_dates:
        actions_by_date[anchor] = store.list_actions(hh_id, anchor, now=now)
        stored = store.get_assessment(hh_id, anchor, "tonight", now=now)
        if stored is not None:
            stored_assessments[anchor] = stored
            continue
        cached = weather_cache.get(r_lat, r_lon, anchor)
        if cached is not None and not cached.is_expired(now):
            weather_by_date[anchor] = cached.result.points
        else:
            missing_weather_dates.append(anchor)

    weather_unavailable = False
    if missing_weather_dates:
        live_provider = _get_weather_live()
        fetch_past = getattr(live_provider, "fetch_past_hourly", None)
        if callable(fetch_past):
            try:
                bulk = fetch_past(r_lat, r_lon, past_days=min(92, days + 1))
                for anchor in missing_weather_dates:
                    sliced = _slice_window_points(bulk.points, anchor)
                    if sliced:
                        weather_by_date[anchor] = sliced
                        slice_result = WeatherResult(
                            points=sliced,
                            source="live",
                            fetched_at=bulk.fetched_at,
                        )
                        weather_cache.put(
                            r_lat,
                            r_lon,
                            anchor,
                            CacheEntry(
                                result=slice_result,
                                fetched_at=now,
                                expires_at=now + CACHE_TTL,
                            ),
                        )
            except UpstreamUnavailable:
                weather_unavailable = True
        else:
            provider = CachingProvider(live=live_provider, cache=weather_cache, clock=_CLOCK)
            for anchor in missing_weather_dates:
                try:
                    fetched = provider.get_window(r_lat, r_lon, anchor)
                    weather_by_date[anchor] = fetched.points
                except UpstreamUnavailable:
                    weather_unavailable = True
                    break

    resp = build_history_response(
        anchor_dates=anchor_dates,
        stored_assessments=stored_assessments,
        weather_by_date=weather_by_date,
        actions_by_date=actions_by_date,
        crops=profile.crops,
        field_position=profile.field_position,
        config=load_thresholds(),
        weather_unavailable=weather_unavailable,
    )
    return resp, weather_unavailable


@app.get("/households/<household_id>/history")
def get_household_history(household_id: str) -> Response[dict[str, Any]]:
    """Return past nights mixing unexpired stored assessments and recomputed weather (F3)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    raw_days = app.current_event.get_query_string_value(name="days")
    try:
        days = parse_history_days(raw_days)
    except ValueError:
        return _error_response(400, "invalid_input", "Query param 'days' must be an integer 1..30.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    yyyymmdd = now.astimezone(IST).strftime("%Y%m%d")
    try:
        store.increment_daily_counter(
            hh_id,
            yyyymmdd,
            "history",
            limit=DAILY_CAPS["history"],
            ttl=int((now + COUNTER_TTL).timestamp()),
            now=now,
        )
    except RateLimitExceeded:
        return _error_response(429, "rate_limited", "Daily history limit reached.")

    resp, weather_unavailable = _compute_history(profile, store, now, days)
    recomputed_count = sum(1 for n in resp.nights if n.data_source == "recomputed")
    metrics.add_metric(name="HistoryRequests", unit=MetricUnit.Count, value=1)
    logger.info(
        "Household history fetched",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "days": days,
            "nights_count": len(resp.nights),
            "recomputed_count": recomputed_count,
            "weather_unavailable": weather_unavailable,
        },
    )
    return _json_response(200, resp.model_dump(mode="json"))


@app.get("/households/<household_id>/suggestions")
def get_household_suggestions(household_id: str) -> Response[dict[str, Any]]:
    """Return deterministic crop exposure ranking and hardier options from crops.json (F5)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    yyyymmdd = now.astimezone(IST).strftime("%Y%m%d")
    try:
        store.increment_daily_counter(
            hh_id,
            yyyymmdd,
            "suggestions",
            limit=DAILY_CAPS["suggestions"],
            ttl=int((now + COUNTER_TTL).timestamp()),
            now=now,
        )
    except RateLimitExceeded:
        return _error_response(429, "rate_limited", "Daily suggestions limit reached.")

    history_resp, _ = _compute_history(profile, store, now, 14)
    suggestions = compute_crop_suggestions(
        household_crops=[c.value for c in profile.crops],
        nights=history_resp.nights,
        config=load_thresholds(),
        catalog=load_crops(),
    )
    logger.info(
        "Crop suggestions computed",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "exposed_count": len(suggestions.exposed),
            "consider_count": len(suggestions.consider),
        },
    )
    return _json_response(200, suggestions.model_dump(mode="json"))


CLOSED_MONTH_CACHE_TTL = timedelta(days=365)
CURRENT_MONTH_CACHE_TTL = timedelta(hours=6)


@app.get("/households/<household_id>/analytics")
def get_household_analytics(household_id: str) -> Response[dict[str, Any]]:
    """Return last 14 nights plus 12-month recomputed frost aggregates (PROMPT_POLISH D1, 3.3)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    raw_months = app.current_event.get_query_string_value(name="months")
    try:
        months = parse_analytics_months(raw_months)
    except ValueError:
        return _error_response(
            400, "invalid_input", "Query param 'months' must be an integer 1..12."
        )

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    yyyymmdd = now.astimezone(IST).strftime("%Y%m%d")
    try:
        store.increment_daily_counter(
            hh_id,
            yyyymmdd,
            "analytics",
            limit=DAILY_CAPS["analytics"],
            ttl=int((now + COUNTER_TTL).timestamp()),
            now=now,
        )
    except RateLimitExceeded:
        return _error_response(429, "rate_limited", "Daily analytics limit reached.")

    today_anchor = night_anchor_date(now)
    history_resp, hist_unavailable = _compute_history(profile, store, now, 14)

    config = load_thresholds()
    month_keys = month_keys_ending_at(today_anchor, months)
    effective_crops = tuple(profile.crops) if profile.crops else ()
    crop_key = ",".join(sorted(c.value for c in effective_crops)) or "sensitive"
    r_lat = round(profile.lat_rounded, 2)
    r_lon = round(profile.lon_rounded, 2)
    pos_key = profile.field_position.value

    cached_months: dict[str, MonthlyFrostStat] = {}
    uncached_keys: list[str] = []
    for mk in month_keys:
        hit = store.get_monthly_cache(r_lat, r_lon, crop_key, pos_key, mk, now=now)
        if hit is not None:
            cached_months[mk] = MonthlyFrostStat.model_validate(hit)
        else:
            uncached_keys.append(mk)

    raw_points_by_anchor: dict[date, list[HourlyPoint]] = {}
    partial_data = hist_unavailable
    if uncached_keys:
        live_provider = _get_weather_live()
        fetch_archive = getattr(live_provider, "fetch_archive_range", None)
        if callable(fetch_archive):
            first_start, _ = month_date_bounds(uncached_keys[0])
            _, last_end = month_date_bounds(uncached_keys[-1])
            safe_end = min(last_end + timedelta(days=1), today_anchor - timedelta(days=2))
            if safe_end >= first_start:
                try:
                    archive_res = fetch_archive(
                        r_lat, r_lon, start_date=first_start, end_date=safe_end
                    )
                    bucketed = group_points_by_ist_anchor(archive_res.points)
                    raw_points_by_anchor.update(bucketed)
                except UpstreamUnavailable:
                    partial_data = True
        else:
            partial_data = True

        # Supplement the newest days (archive lags 2-5 days) via forecast past_days if available.
        fetch_past = getattr(live_provider, "fetch_past_hourly", None)
        if callable(fetch_past):
            try:
                recent = fetch_past(r_lat, r_lon, past_days=14)
                for anchor_dt, pts in group_points_by_ist_anchor(recent.points).items():
                    if anchor_dt not in raw_points_by_anchor:
                        raw_points_by_anchor[anchor_dt] = pts
            except UpstreamUnavailable:
                partial_data = True

    resp = aggregate_analytics(
        recent_nights=history_resp.nights,
        month_keys=month_keys,
        cached_months=cached_months,
        raw_points_by_anchor=raw_points_by_anchor,
        crops=profile.crops,
        field_position=profile.field_position,
        config=config,
        partial_data=partial_data,
    )

    # Persist newly computed months (closed months: 365 days; current/recent month: 6 hours).
    closed_cutoff = today_anchor - timedelta(days=5)
    for stat in resp.months:
        if stat.month in cached_months or stat.nights_total == 0:
            continue
        _, m_end = month_date_bounds(stat.month)
        ttl_delta = CLOSED_MONTH_CACHE_TTL if m_end < closed_cutoff else CURRENT_MONTH_CACHE_TTL
        store.put_monthly_cache(
            r_lat,
            r_lon,
            crop_key,
            pos_key,
            stat.month,
            stat.model_dump(mode="json"),
            ttl=int((now + ttl_delta).timestamp()),
        )

    metrics.add_metric(name="AnalyticsRequests", unit=MetricUnit.Count, value=1)
    logger.info(
        "Household analytics computed",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "months_requested": months,
            "months_returned": len(resp.months),
            "high_nights": resp.summary.high_nights_12m,
            "partial_data": partial_data,
        },
    )
    return _json_response(200, resp.model_dump(mode="json"))


@app.get("/tonight/<household_id>")
def get_tonight(household_id: str) -> Response[dict[str, Any]]:
    """Return tonight's explained frost assessment and advice (200 even if weather is down)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    raw_scenario = app.current_event.get_query_string_value(name="scenario")
    raw_kind = app.current_event.get_query_string_value(name="kind")
    call_kind: Literal["4pm", "8pm"] = "4pm"
    if raw_kind is not None:
        cleaned_kind = raw_kind.strip()
        if cleaned_kind == "8pm":
            call_kind = "8pm"
        elif cleaned_kind == "4pm":
            call_kind = "4pm"
        else:
            return _error_response(400, "invalid_input", "Query param 'kind' must be 4pm or 8pm.")
    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    config = load_thresholds()
    catalog = load_advice()
    warnings: list[str] = []
    weather_result: WeatherResult | None = None
    scenario_info: ScenarioInfo | None = None
    assess_kind = "tonight"
    store_anchor = night_anchor_date(now)

    if raw_scenario is not None:
        try:
            meta, weather_result = _load_replay(
                raw_scenario, profile.lat_rounded, profile.lon_rounded
            )
        except NotFound:
            return _error_response(404, "not_found", "Replay scenario not found.")
        anchor = meta.night_date
        scenario_info = _to_scenario_info(meta)
        assess_kind = f"replay-{meta.id}"
        warnings.append(
            f"Replay of a recorded night: {meta.location}, {meta.night_date.isoformat()}. "
            "Not live data."
        )
    else:
        anchor = store_anchor
        provider = CachingProvider(
            live=_get_weather_live(),
            cache=StoreWeatherCache(store, _CLOCK),
            clock=_CLOCK,
        )
        try:
            weather_result = provider.get_window(profile.lat_rounded, profile.lon_rounded, anchor)
            if weather_result.source == "cache":
                warnings.append("Using cached forecast (less than 12 hours old).")
        except UpstreamUnavailable:
            warnings.append("Weather forecast unavailable and no valid cached forecast found.")

    points = weather_result.points if weather_result is not None else ()
    data_source = weather_result.source if weather_result is not None else "live"
    assessment = assess_night(
        points,
        anchor_date=anchor,
        crops=profile.crops,
        config=config,
        field_position=profile.field_position,
    )
    if assessment.level == RiskLevel.INSUFFICIENT_DATA and not warnings:
        warnings.append("Fewer than 6 usable hourly observations in the 22:00-07:00 IST window.")

    script = render_call(
        assessment,
        HouseholdContext(first_name=profile.first_name, crops=profile.crops),
        call_kind,
        catalog=catalog,
    )
    active_modules = evaluate_modules(
        ModuleInput(
            assessment=assessment,
            crops=profile.crops,
            animals=profile.animals,
            heater_type=profile.heater_type,
            kind=call_kind,
            config=config,
            min_t2m_c=min_window_t2m_c(assessment.inputs),
        ),
        catalog,
    )
    all_module_actions = [action for mod in active_modules for action in mod.actions]
    stored_actions = store.list_actions(hh_id, store_anchor, now=now)
    status_by_id = {
        str(a.get("action_id")): str(a.get("status", "pending")) for a in stored_actions
    }
    advice_actions = [a.model_copy(update={}) for a in all_module_actions]
    id_prefix = f"replay_{scenario_info.id}_" if scenario_info is not None else ""
    merged_for_summary = [
        {
            "action_id": f"{id_prefix}{a.id}",
            "status": status_by_id.get(f"{id_prefix}{a.id}", "pending"),
        }
        for a in advice_actions
    ]
    win_start, win_end = night_window(anchor)
    resp = TonightResponse(
        household_id=hh_id,
        anchor_date=anchor.isoformat(),
        data_source=data_source,
        generated_at=now.astimezone(IST).isoformat(),
        model_version=RULES_VERSION,
        params_version=config.params_version,
        window_start=win_start.isoformat(),
        window_end=win_end.isoformat(),
        assessment=assessment,
        advice=AdviceSummary(
            text_hi=script.text_hi,
            text_en=script.text_en,
            actions=list(advice_actions),
            numbers_used=list(script.numbers_used),
            cold_risk=script.cold_risk,
            hindi_reviewed=script.hindi_reviewed,
            simulated=script.simulated,
        ),
        warnings=warnings,
        inputs=[p.model_dump(mode="json") for p in assessment.inputs],
        action_statuses={
            f"{id_prefix}{a.id}": status_by_id.get(f"{id_prefix}{a.id}", "pending")
            for a in advice_actions
        },
        action_summary=summarize_actions(merged_for_summary),
        scenario=scenario_info,
        modules=list(active_modules),
    )
    store.put_assessment(
        hh_id,
        store_anchor,
        assess_kind,
        resp.model_dump(mode="json"),
        ttl=int((now + ASSESSMENT_TTL).timestamp()),
    )
    metrics.add_metric(name="AssessmentsRun", unit=MetricUnit.Count, value=1)
    log_extra: dict[str, Any] = {
        "request_id": _request_id(),
        "hh_ref": hash_household_ref(hh_id),
        "data_source": data_source,
        "level": str(assessment.level),
    }
    if scenario_info is not None:
        log_extra["scenario_id"] = scenario_info.id
    logger.info("Tonight assessment generated", extra=log_extra)
    return _json_response(200, resp.model_dump(mode="json"))


def _overlay_action_statuses(
    actions: list[dict[str, Any]], stored: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], ActionSummary]:
    by_id = {str(a.get("action_id")): str(a.get("status", "pending")) for a in stored}
    merged: list[dict[str, Any]] = []
    for act in actions:
        aid = str(act.get("action_id", ""))
        item = dict(act)
        item["status"] = by_id.get(aid, str(item.get("status", "pending")))
        merged.append(item)
    return merged, summarize_actions(merged)


def _build_call_response(
    record: dict[str, Any],
    audio_cache: AudioCache,
    stored_actions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build call response with a freshly signed 15-min URL and live action statuses."""
    audio_key = record.get("audio_key")
    audio_url: str | None = None
    audio_status = "unavailable"
    if isinstance(audio_key, str) and audio_key:
        try:
            audio_url = audio_cache.sign_get(audio_key)
            audio_status = "ready"
        except (ClientError, BotoCoreError, OSError):
            audio_url = None
            audio_status = "unavailable"
    actions, summary = _overlay_action_statuses(list(record["actions"]), stored_actions or [])
    return {
        "call_id": record["call_id"],
        "kind": record["kind"],
        "text_hi": record["text_hi"],
        "text_en": record["text_en"],
        "actions": actions,
        "action_summary": summary.model_dump(),
        "audio_url": audio_url,
        "audio_status": audio_status,
        "data_source": record["data_source"],
        "scenario": record.get("scenario"),
        "modules": record.get("modules", []),
        "simulated": True,
        "generated_at": record["generated_at"],
    }


@app.post("/calls/<household_id>/run")
def run_call(household_id: str) -> Response[dict[str, Any]]:
    """Generate an idempotent simulated Hindi voice call and cache audio in S3 (L6, E21, E27)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    raw_body = app.current_event.decoded_body or ""
    if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
        return _error_response(400, "invalid_input", "Request body exceeds 256 KB limit.")
    try:
        data = json.loads(raw_body)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        req = CallRunRequest.model_validate(data)
    except (json.JSONDecodeError, ValidationError, ValueError):
        return _error_response(400, "invalid_input", "Invalid call run request payload.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    store_anchor = night_anchor_date(now)
    scenario_info: ScenarioInfo | None = None
    replay_result: WeatherResult | None = None
    eval_anchor = store_anchor
    call_kind_key: str = req.kind

    if req.scenario is not None:
        try:
            meta, replay_result = _load_replay(
                req.scenario, profile.lat_rounded, profile.lon_rounded
            )
        except NotFound:
            return _error_response(404, "not_found", "Replay scenario not found.")
        scenario_info = _to_scenario_info(meta)
        eval_anchor = meta.night_date
        call_kind_key = f"{req.kind}-replay-{meta.id}"

    audio_cache = _get_audio_cache()
    existing = store.get_call(hh_id, store_anchor, call_kind_key, now=now)
    if existing is not None:
        stored_actions = store.list_actions(hh_id, store_anchor, now=now)
        return _json_response(200, _build_call_response(existing, audio_cache, stored_actions))

    yyyymmdd = now.astimezone(IST).strftime("%Y%m%d")
    try:
        store.increment_daily_counter(
            hh_id,
            yyyymmdd,
            "calls",
            limit=DAILY_CAPS["calls"],
            ttl=int((now + COUNTER_TTL).timestamp()),
            now=now,
        )
    except RateLimitExceeded:
        return _error_response(429, "rate_limited", "Daily call limit reached.")

    config = load_thresholds()
    catalog = load_advice()
    weather_result: WeatherResult | None = replay_result
    if scenario_info is None:
        provider = CachingProvider(
            live=_get_weather_live(),
            cache=StoreWeatherCache(store, _CLOCK),
            clock=_CLOCK,
        )
        try:
            weather_result = provider.get_window(
                profile.lat_rounded, profile.lon_rounded, store_anchor
            )
        except UpstreamUnavailable:
            weather_result = None

    points = weather_result.points if weather_result is not None else ()
    data_source = weather_result.source if weather_result is not None else "live"
    assessment = assess_night(
        points,
        anchor_date=eval_anchor,
        crops=profile.crops,
        config=config,
        field_position=profile.field_position,
    )
    script = render_call(
        assessment,
        HouseholdContext(first_name=profile.first_name, crops=profile.crops),
        req.kind,
        catalog=catalog,
    )
    active_modules = evaluate_modules(
        ModuleInput(
            assessment=assessment,
            crops=profile.crops,
            animals=profile.animals,
            heater_type=profile.heater_type,
            kind=req.kind,
            config=config,
            min_t2m_c=min_window_t2m_c(assessment.inputs),
        ),
        catalog,
    )

    audio_key: str | None = None
    try:
        audio_key, cache_hit = audio_cache.get_or_synthesize(script.text_hi, lang="hi-IN")
        logger.info(
            "Audio prepared",
            extra={
                "request_id": _request_id(),
                "hh_ref": hash_household_ref(hh_id),
                "cache_hit": cache_hit,
            },
        )
    except (UpstreamUnavailable, ValueError, ClientError, BotoCoreError, OSError) as exc:
        logger.warning(
            "Polly fallback used",
            extra={
                "request_id": _request_id(),
                "hh_ref": hash_household_ref(hh_id),
                "error_type": type(exc).__name__,
            },
        )
        metrics.add_dimension(name="reason", value="polly")
        metrics.add_metric(name="FallbackUsed", unit=MetricUnit.Count, value=1)

    id_prefix = f"replay_{scenario_info.id}_" if scenario_info is not None else ""
    actions_payload = [
        {
            "action_id": f"{id_prefix}{action.id}",
            "module": mod.name,
            "rank": action.rank,
            "text_hi": action.text_hi,
            "text_en": action.text_en,
            "status": "pending",
        }
        for mod in active_modules
        for action in mod.actions
    ]
    modules_payload = [
        {
            "name": mod.name,
            "level": str(mod.level),
            "trigger_c": mod.trigger_c,
            "reason": mod.reason,
            "actions": [
                {
                    "action_id": f"{id_prefix}{action.id}",
                    "rank": action.rank,
                    "text_hi": action.text_hi,
                    "text_en": action.text_en,
                    "status": "pending",
                }
                for action in mod.actions
            ],
        }
        for mod in active_modules
    ]
    call_id = f"{eval_anchor.isoformat()}-{call_kind_key}-{hash_household_ref(hh_id)}"
    record: dict[str, Any] = {
        "call_id": call_id,
        "kind": req.kind,
        "text_hi": script.text_hi,
        "text_en": script.text_en,
        "actions": actions_payload,
        "modules": modules_payload,
        "audio_key": audio_key,
        "data_source": data_source,
        "scenario": scenario_info.model_dump() if scenario_info is not None else None,
        "simulated": True,
        "generated_at": now.astimezone(IST).isoformat(),
    }

    try:
        store.put_call(
            hh_id,
            store_anchor,
            call_kind_key,
            record,
            ttl=int((now + CALL_TTL).timestamp()),
            if_not_exists=True,
        )
    except AlreadyExists:
        winner = store.get_call(hh_id, store_anchor, call_kind_key, now=now)
        if winner is not None:
            stored_actions = store.list_actions(hh_id, store_anchor, now=now)
            return _json_response(200, _build_call_response(winner, audio_cache, stored_actions))

    for act in actions_payload:
        try:
            store.put_action(
                hh_id,
                store_anchor,
                str(act["action_id"]),
                act,
                ttl=int((now + ACTION_TTL).timestamp()),
                if_not_exists=True,
            )
        except AlreadyExists:
            continue

    stored_actions = store.list_actions(hh_id, store_anchor, now=now)
    metrics.add_metric(name="CallsGenerated", unit=MetricUnit.Count, value=1)
    call_log_extra: dict[str, Any] = {
        "request_id": _request_id(),
        "hh_ref": hash_household_ref(hh_id),
        "kind": req.kind,
        "data_source": data_source,
        "audio_ready": audio_key is not None,
    }
    if scenario_info is not None:
        call_log_extra["scenario_id"] = scenario_info.id
    logger.info("Call generated", extra=call_log_extra)
    return _json_response(200, _build_call_response(record, audio_cache, stored_actions))


@app.post("/actions/<household_id>/<action_id>/confirm")
def confirm_action(household_id: str, action_id: str) -> Response[dict[str, Any]]:
    """Confirm an action as done or skipped (idempotent no-op on repeat, 409 on reversal; E28)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    raw_body = app.current_event.decoded_body or ""
    if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
        return _error_response(400, "invalid_input", "Request body exceeds 256 KB limit.")
    try:
        data = json.loads(raw_body)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        req = ActionConfirmRequest.model_validate(data)
    except (json.JSONDecodeError, ValidationError, ValueError):
        return _error_response(400, "invalid_input", "Invalid action confirmation payload.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    anchor = night_anchor_date(now)
    current_item = store.get_action(hh_id, anchor, action_id, now=now)
    if current_item is None:
        return _error_response(404, "not_found", "Action not found.")

    current_status = ActionStatus(str(current_item.get("status", "pending")))
    target_status = ActionStatus(req.status)
    try:
        final_status, changed = transition_action(current_status, target_status)
    except InvalidTransition:
        return _error_response(
            409,
            "invalid_transition",
            f"Cannot change action from '{current_status}' to '{target_status}'.",
        )

    updated_iso = now.astimezone(IST).isoformat()
    if changed:
        try:
            store.update_action_status(
                hh_id,
                anchor,
                action_id,
                expected_status=str(current_status),
                new_status=str(final_status),
                updated_at=updated_iso,
                ttl=int((now + ACTION_TTL).timestamp()),
            )
            metrics.add_metric(name="ActionsConfirmed", unit=MetricUnit.Count, value=1)
        except AlreadyExists:
            winner = store.get_action(hh_id, anchor, action_id, now=now)
            if winner is None:
                return _error_response(404, "not_found", "Action not found.")
            winner_status = ActionStatus(str(winner.get("status", "pending")))
            if winner_status != target_status:
                return _error_response(
                    409,
                    "invalid_transition",
                    f"Cannot change action from '{winner_status}' to '{target_status}'.",
                )
            changed = False
            final_status = winner_status

    summary = summarize_actions(store.list_actions(hh_id, anchor, now=now))
    logger.info(
        "Action confirmed",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "action_id": action_id,
            "status": str(final_status),
            "changed": changed,
        },
    )
    return _json_response(
        200,
        {
            "action_id": action_id,
            "status": str(final_status),
            "changed": changed,
            "updated_at": updated_iso,
            "summary": summary.model_dump(),
        },
    )


def _evaluate_advisor_state(
    profile: HouseholdProfile,
    store: Store,
    now: datetime,
    scenario: str | None,
) -> tuple[Assessment, list[ModuleResult], str]:
    config = load_thresholds()
    catalog = load_advice()
    store_anchor = night_anchor_date(now)
    weather_result: WeatherResult | None = None
    eval_anchor = store_anchor

    if scenario is not None:
        meta, weather_result = _load_replay(scenario, profile.lat_rounded, profile.lon_rounded)
        eval_anchor = meta.night_date
    else:
        provider = CachingProvider(
            live=_get_weather_live(),
            cache=StoreWeatherCache(store, _CLOCK),
            clock=_CLOCK,
        )
        try:
            weather_result = provider.get_window(
                profile.lat_rounded, profile.lon_rounded, store_anchor
            )
        except UpstreamUnavailable:
            weather_result = None

    points = weather_result.points if weather_result is not None else ()
    data_source = weather_result.source if weather_result is not None else "live"
    assessment = assess_night(
        points,
        anchor_date=eval_anchor,
        crops=profile.crops,
        config=config,
        field_position=profile.field_position,
    )
    active_modules = evaluate_modules(
        ModuleInput(
            assessment=assessment,
            crops=profile.crops,
            animals=profile.animals,
            heater_type=profile.heater_type,
            kind="8pm",
            config=config,
            min_t2m_c=min_window_t2m_c(assessment.inputs),
        ),
        catalog,
    )
    return assessment, list(active_modules), data_source


@app.post("/advisor/context")
def advisor_context() -> Response[dict[str, Any]]:
    """Build grounded, injection-hardened prompt context and deterministic rules answer (F4)."""
    raw_body = app.current_event.decoded_body or ""
    if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
        return _error_response(400, "invalid_input", "Request body exceeds 256 KB limit.")
    try:
        data = json.loads(raw_body)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        req = AdvisorContextRequest.model_validate(data)
        hh_id = parse_household_id(req.household_id)
        question = sanitize_question(req.question)
    except (json.JSONDecodeError, ValidationError, ValueError):
        return _error_response(400, "invalid_input", "Invalid advisor context request payload.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    yyyymmdd = now.astimezone(IST).strftime("%Y%m%d")
    try:
        store.increment_daily_counter(
            hh_id,
            yyyymmdd,
            "questions",
            limit=DAILY_CAPS["questions"],
            ttl=int((now + COUNTER_TTL).timestamp()),
            now=now,
        )
    except RateLimitExceeded:
        return _error_response(429, "rate_limited", "Daily question limit reached.")

    try:
        assessment, active_modules, data_source = _evaluate_advisor_state(
            profile, store, now, req.scenario
        )
    except NotFound:
        return _error_response(404, "not_found", "Replay scenario not found.")

    intent = classify_intent(question)
    facts = build_facts(assessment, data_source=data_source)
    all_actions = [a for mod in active_modules for a in mod.actions]
    allowed_action_ids = [a.id for a in all_actions]
    allowed_numbers = extract_allowed_numbers(assessment, active_modules)
    actions_summary = (
        "; ".join(f"{a.id}: {a.text_hi if req.lang == 'hi' else a.text_en}" for a in all_actions)
        or "no actions"
    )
    crop_suggestions = compute_crop_suggestions(
        household_crops=[c.value for c in profile.crops],
        nights=(),
        config=load_thresholds(),
        catalog=load_crops(),
    )
    consider_tuples = [
        (c.name_en, c.name_hi, c.frost_class.value) for c in crop_suggestions.consider
    ]
    crop_shortlist_summary = ", ".join(
        f"{c.name_en} ({c.frost_class.value})" for c in crop_suggestions.consider
    )
    rules_answer = build_deterministic_fallback(
        intent=intent,
        assessment=assessment,
        modules=active_modules,
        lang=req.lang,
        catalog=load_advice(),
        consider_crops=consider_tuples,
    )
    context_id = str(uuid4())
    store.put_advisor_ctx(
        hh_id,
        context_id,
        {
            "lang": req.lang,
            "intent": intent,
            "prompt_version": ADVISOR_PROMPT_VERSION,
            "scenario": req.scenario,
        },
        ttl=int((now + ADVISOR_CTX_TTL).timestamp()),
    )

    logger.info(
        "Advisor context built",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "prompt_version": ADVISOR_PROMPT_VERSION,
            "intent": intent,
            "lang": req.lang,
        },
    )
    return _json_response(
        200,
        {
            "context_id": context_id,
            "system_prompt": build_system_prompt(
                lang=req.lang,
                facts_summary=facts.summary_line,
                allowed_action_ids=allowed_action_ids,
                allowed_numbers=allowed_numbers,
                actions_summary=actions_summary,
                crop_shortlist_summary=crop_shortlist_summary,
            ),
            "user_message": build_user_message(question),
            "facts": facts.model_dump(mode="json"),
            "allowed_action_ids": allowed_action_ids,
            "allowed_numbers": allowed_numbers,
            "prompt_version": ADVISOR_PROMPT_VERSION,
            "max_tokens": ADVISOR_MAX_TOKENS,
            "rules_answer": rules_answer,
        },
    )


@app.post("/advisor/verify")
def advisor_verify() -> Response[dict[str, Any]]:
    """Verify untrusted LLM JSON output by recomputing allowed facts from state (F4, L-2)."""
    raw_body = app.current_event.decoded_body or ""
    if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
        return _error_response(400, "invalid_input", "Request body exceeds 256 KB limit.")
    try:
        data = json.loads(raw_body)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        req = AdvisorVerifyRequest.model_validate(data)
        hh_id = parse_household_id(req.household_id)
    except (json.JSONDecodeError, ValidationError, ValueError):
        return _error_response(400, "invalid_input", "Invalid advisor verify request payload.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    ctx = store.get_advisor_ctx(hh_id, req.context_id, now=now) or {}
    lang = "hi" if ctx.get("lang") == "hi" else "en"
    intent = str(ctx.get("intent", "general"))
    scenario = ctx.get("scenario") if isinstance(ctx.get("scenario"), str) else None
    prompt_version = str(ctx.get("prompt_version", ADVISOR_PROMPT_VERSION))

    try:
        assessment, active_modules, _ = _evaluate_advisor_state(profile, store, now, scenario)
    except NotFound:
        assessment, active_modules, _ = _evaluate_advisor_state(profile, store, now, None)

    allowed_action_ids = {a.id for mod in active_modules for a in mod.actions}
    allowed_numbers = set(extract_allowed_numbers(assessment, active_modules))
    outcome = verify_model_output(
        req.model_output,
        allowed_action_ids=allowed_action_ids,
        allowed_numbers=allowed_numbers,
        lang=lang,
    )

    if outcome.verified and outcome.text is not None:
        metrics.add_metric(name="AdvisorVerified", unit=MetricUnit.Count, value=1)
        logger.info(
            "Advisor output verified",
            extra={
                "request_id": _request_id(),
                "hh_ref": hash_household_ref(hh_id),
                "prompt_version": prompt_version,
                "verified": True,
            },
        )
        return _json_response(
            200,
            {
                "verified": True,
                "text": outcome.text,
                "used_action_ids": outcome.used_action_ids,
            },
        )

    reason = outcome.reason or "verification_failed"
    crop_suggestions = compute_crop_suggestions(
        household_crops=[c.value for c in profile.crops],
        nights=(),
        config=load_thresholds(),
        catalog=load_crops(),
    )
    fallback_text = build_deterministic_fallback(
        intent=intent,
        assessment=assessment,
        modules=active_modules,
        lang=lang,
        catalog=load_advice(),
        consider_crops=[
            (c.name_en, c.name_hi, c.frost_class.value) for c in crop_suggestions.consider
        ],
    )
    metrics.add_dimension(name="reason", value=reason)
    metrics.add_metric(name="AdvisorRejected", unit=MetricUnit.Count, value=1)
    logger.info(
        "Advisor output rejected",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "prompt_version": prompt_version,
            "verified": False,
            "reason": reason,
        },
    )
    return _json_response(
        200,
        {
            "verified": False,
            "fallback_text": fallback_text,
            "reason": reason,
        },
    )


def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    """AWS Lambda entrypoint for API Gateway HTTP API v2 events."""
    result = app.resolve(event, context)
    req_ctx = event.get("requestContext")
    if isinstance(req_ctx, dict):
        req_id = req_ctx.get("requestId")
        if isinstance(req_id, str) and req_id:
            headers = result.setdefault("headers", {})
            headers.setdefault("x-request-id", req_id)
    return result
