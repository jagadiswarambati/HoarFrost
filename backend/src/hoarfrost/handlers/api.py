"""Thin HTTP API Lambda handler (L1 health + L5 households and tonight assessment)."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response, content_types
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.event_handler.openapi.exceptions import RequestValidationError
from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import BaseModel, ConfigDict, ValidationError

from hoarfrost import __version__
from hoarfrost.adapters.caching_weather import CachingProvider
from hoarfrost.adapters.dynamo_store import DynamoStore, StoreWeatherCache
from hoarfrost.adapters.open_meteo import OpenMeteoProvider
from hoarfrost.domain.advice import (
    ActionItem,
    HouseholdContext,
    load_advice,
    render_call,
)
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.errors import UpstreamUnavailable
from hoarfrost.domain.households import (
    MAX_BODY_BYTES,
    HouseholdCreateRequest,
    HouseholdProfile,
    hash_household_ref,
    parse_household_id,
)
from hoarfrost.domain.models import Assessment, RiskLevel
from hoarfrost.domain.risk import RULES_VERSION, assess_night
from hoarfrost.domain.timeutil import IST, night_anchor_date, night_window
from hoarfrost.ports.clock import Clock
from hoarfrost.ports.store import AlreadyExists, Store
from hoarfrost.ports.weather import WeatherProvider, WeatherResult

logger = Logger(service="hoarfrost")
app = APIGatewayHttpResolver(enable_validation=True)

HOUSEHOLD_TTL = timedelta(days=14)
ASSESSMENT_TTL = timedelta(days=7)

ALLOWED_METHODS_BY_PATH: dict[str, frozenset[str]] = {
    "/health": frozenset({"GET"}),
    "/households": frozenset({"POST"}),
    "/households/{id}": frozenset({"GET"}),
    "/tonight/{id}": frozenset({"GET"}),
}


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


_CLOCK: Clock = _SystemClock()
_STORE: Store | None = None
_WEATHER_LIVE: WeatherProvider | None = None


def configure_dependencies(
    *,
    store: Store | None = None,
    weather_live: WeatherProvider | None = None,
    clock: Clock | None = None,
) -> None:
    """Inject dependencies for offline handler tests."""
    global _STORE, _WEATHER_LIVE, _CLOCK
    if store is not None:
        _STORE = store
    if weather_live is not None:
        _WEATHER_LIVE = weather_live
    if clock is not None:
        _CLOCK = clock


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


@app.not_found
def handle_not_found(exc: NotFoundError) -> Response[dict[str, Any]]:
    """Return 405 for known paths with wrong HTTP method, else 404 (E14)."""
    _ = exc
    allowed = _match_allowed_methods(_normalized_path())
    if allowed:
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


@app.get("/health")
def health() -> HealthResponse:
    """Return service liveness, version, and AWS region."""
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "unknown"
    return HealthResponse(status="ok", version=__version__, region=region)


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


@app.get("/tonight/<household_id>")
def get_tonight(household_id: str) -> Response[dict[str, Any]]:
    """Return tonight's explained frost assessment and advice (200 even if weather is down)."""
    try:
        hh_id = parse_household_id(household_id)
    except ValueError:
        return _error_response(400, "invalid_input", "Malformed household id.")

    now = _CLOCK.now()
    store = _get_store()
    profile = store.get_household(hh_id, now=now)
    if profile is None:
        return _error_response(404, "not_found", "Household not found.")

    anchor = night_anchor_date(now)
    config = load_thresholds()
    catalog = load_advice()
    warnings: list[str] = []
    weather_result: WeatherResult | None = None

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
        "4pm",
        catalog=catalog,
    )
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
            actions=list(script.actions),
            numbers_used=list(script.numbers_used),
            cold_risk=script.cold_risk,
            hindi_reviewed=script.hindi_reviewed,
            simulated=script.simulated,
        ),
        warnings=warnings,
        inputs=[p.model_dump(mode="json") for p in assessment.inputs],
    )
    store.put_assessment(
        hh_id,
        anchor,
        "tonight",
        resp.model_dump(mode="json"),
        ttl=int((now + ASSESSMENT_TTL).timestamp()),
    )
    logger.info(
        "Tonight assessment generated",
        extra={
            "request_id": _request_id(),
            "hh_ref": hash_household_ref(hh_id),
            "data_source": data_source,
            "level": str(assessment.level),
        },
    )
    return _json_response(200, resp.model_dump(mode="json"))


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
