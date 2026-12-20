"""Pure domain models and aggregation for past night trends (F3, FR-10, E53-E57)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from hoarfrost.domain.config import ThresholdsConfig
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint, RiskLevel
from hoarfrost.domain.risk import assess_night

DEFAULT_HISTORY_DAYS = 14
MIN_HISTORY_DAYS = 1
MAX_HISTORY_DAYS = 30
_STRICT_INT_RE = re.compile(r"^[0-9]+$")

HISTORY_HONESTY_NOTE = (
    "Past nights are recomputed from model weather data with the same rules, not sensor readings."
)
HISTORY_STORED_ONLY_NOTE = (
    "Past weather data was unavailable; showing stored assessments only (not sensor readings)."
)
HISTORY_DEGRADED_NOTE = (
    "Past nights are recomputed from model weather data with the same rules, not sensor readings. "
    "Some nights could not be loaded because weather data was unavailable."
)


class HistoryNight(BaseModel):
    """Single night entry returned by GET /households/{id}/history."""

    model_config = ConfigDict(frozen=True)

    date: str
    level: RiskLevel
    min_temp_c: float | None
    ground_temp_c: float | None
    threshold_c: float | None
    data_source: Literal["stored", "recomputed"]
    actions_done: int
    actions_total: int


class HistorySummary(BaseModel):
    """Aggregated summary over the returned history nights."""

    model_config = ConfigDict(frozen=True)

    nights_at_risk: int
    coldest_night: str | None
    coldest_temp_c: float | None
    adherence_pct: float | None


class HistoryResponse(BaseModel):
    """Response payload for GET /households/{id}/history."""

    model_config = ConfigDict(frozen=True)

    nights: list[HistoryNight]
    summary: HistorySummary
    note: str


def parse_history_days(raw: str | None) -> int:
    """Validate optional ``days`` query string as an integer in [1, 30] (E55)."""
    if raw is None:
        return DEFAULT_HISTORY_DAYS
    cleaned = raw.strip()
    if not _STRICT_INT_RE.match(cleaned):
        raise ValueError("days must be an integer between 1 and 30")
    value = int(cleaned)
    if value < MIN_HISTORY_DAYS or value > MAX_HISTORY_DAYS:
        raise ValueError("days must be between 1 and 30")
    return value


def history_anchor_dates(end_anchor: date, days: int) -> tuple[date, ...]:
    """Return ``days`` anchor dates in chronological order ending on ``end_anchor``."""
    return tuple(end_anchor - timedelta(days=offset) for offset in range(days - 1, -1, -1))


def _round_opt(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value), 1)


def _as_float_opt(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _stored_night(
    anchor: date,
    payload: Mapping[str, Any],
    actions_done: int,
    actions_total: int,
) -> HistoryNight:
    assessment = payload.get("assessment")
    assess_map = assessment if isinstance(assessment, Mapping) else {}
    raw_level = str(assess_map.get("level", RiskLevel.INSUFFICIENT_DATA.value))
    try:
        level = RiskLevel(raw_level)
    except ValueError:
        level = RiskLevel.INSUFFICIENT_DATA

    inputs = assess_map.get("inputs")
    min_temp: float | None = None
    if isinstance(inputs, list):
        temps = [
            _as_float_opt(p.get("temp_2m_c"))
            for p in inputs
            if isinstance(p, Mapping) and _as_float_opt(p.get("temp_2m_c")) is not None
        ]
        numeric_temps = [t for t in temps if t is not None]
        if numeric_temps:
            min_temp = min(numeric_temps)
    if min_temp is None:
        min_temp = _as_float_opt(assess_map.get("t_2m_c"))

    ground_temp = _as_float_opt(assess_map.get("t_ground_c"))
    threshold = _as_float_opt(assess_map.get("threshold_c"))
    return HistoryNight(
        date=anchor.isoformat(),
        level=level,
        min_temp_c=_round_opt(min_temp),
        ground_temp_c=_round_opt(ground_temp),
        threshold_c=_round_opt(threshold),
        data_source="stored",
        actions_done=actions_done,
        actions_total=actions_total,
    )


def _action_counts(actions: Sequence[Mapping[str, Any]] | None) -> tuple[int, int]:
    if not actions:
        return 0, 0
    total = len(actions)
    done = sum(1 for item in actions if str(item.get("status", "pending")) == "done")
    return done, total


def build_history_response(
    *,
    anchor_dates: Sequence[date],
    stored_assessments: Mapping[date, Mapping[str, Any]],
    weather_by_date: Mapping[date, Sequence[HourlyPoint]],
    actions_by_date: Mapping[date, Sequence[Mapping[str, Any]]],
    crops: Sequence[CropClass],
    field_position: FieldPosition,
    config: ThresholdsConfig,
    weather_unavailable: bool = False,
) -> HistoryResponse:
    """Build deterministic past-trends response mixing stored and recomputed nights.

    Stored assessments are preferred as-is (E56). Missing nights are recomputed via the
    same pure ``assess_night`` engine when past weather points are available. When
    weather is unavailable, only stored nights are included (E54).
    """
    nights: list[HistoryNight] = []
    skipped_missing = False

    for anchor in anchor_dates:
        done, total = _action_counts(actions_by_date.get(anchor))
        stored = stored_assessments.get(anchor)
        if stored is not None:
            nights.append(_stored_night(anchor, stored, done, total))
            continue

        points = weather_by_date.get(anchor)
        if not points:
            skipped_missing = True
            continue

        assessment = assess_night(
            tuple(points),
            anchor_date=anchor,
            crops=tuple(crops),
            config=config,
            field_position=field_position,
        )
        numeric_temps = [p.temp_2m_c for p in assessment.inputs if p.temp_2m_c is not None]
        min_temp = min(numeric_temps) if numeric_temps else assessment.t_2m_c
        nights.append(
            HistoryNight(
                date=anchor.isoformat(),
                level=assessment.level,
                min_temp_c=_round_opt(min_temp),
                ground_temp_c=_round_opt(assessment.t_ground_c),
                threshold_c=_round_opt(assessment.threshold_c),
                data_source="recomputed",
                actions_done=done,
                actions_total=total,
            )
        )

    nights_at_risk = sum(1 for n in nights if n.level in (RiskLevel.HIGH, RiskLevel.WATCH))
    coldest_night: str | None = None
    coldest_temp_c: float | None = None
    for night in nights:
        candidate = night.ground_temp_c if night.ground_temp_c is not None else night.min_temp_c
        if candidate is None:
            continue
        if coldest_temp_c is None or candidate < coldest_temp_c:
            coldest_temp_c = candidate
            coldest_night = night.date

    total_actions = sum(n.actions_total for n in nights if n.actions_total > 0)
    total_done = sum(n.actions_done for n in nights if n.actions_total > 0)
    adherence_pct: float | None = (
        round((total_done / total_actions) * 100.0, 1) if total_actions > 0 else None
    )

    if weather_unavailable and not any(n.data_source == "recomputed" for n in nights):
        note = HISTORY_STORED_ONLY_NOTE
    elif weather_unavailable and skipped_missing:
        note = HISTORY_DEGRADED_NOTE
    else:
        note = HISTORY_HONESTY_NOTE

    return HistoryResponse(
        nights=nights,
        summary=HistorySummary(
            nights_at_risk=nights_at_risk,
            coldest_night=coldest_night,
            coldest_temp_c=coldest_temp_c,
            adherence_pct=adherence_pct,
        ),
        note=note,
    )
