"""Pure domain aggregation for 12-month frost analytics (PROMPT_POLISH D1, 3.3)."""

from __future__ import annotations

import calendar
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from hoarfrost.domain.config import ThresholdsConfig
from hoarfrost.domain.history import HistoryNight
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint, RiskLevel
from hoarfrost.domain.risk import assess_night

DEFAULT_ANALYTICS_MONTHS = 12
MIN_ANALYTICS_MONTHS = 1
MAX_ANALYTICS_MONTHS = 12
MIN_COMPARISON_NIGHTS = 60
_STRICT_INT_RE = re.compile(r"^[0-9]+$")

ANALYTICS_NOTE = "Recomputed from model data with the same rules used tonight, not sensor readings."
ANALYTICS_PARTIAL_NOTE = (
    "Recomputed from model data with the same rules used tonight, not sensor readings. "
    "Some historical months could not be loaded because Open-Meteo archive data was unavailable."
)


class MonthlyFrostStat(BaseModel):
    """Per-calendar-month frost risk aggregate derived deterministically from hourly points."""

    model_config = ConfigDict(frozen=True)

    month: str  # YYYY-MM
    nights_high: int
    nights_watch: int
    nights_total: int
    coldest_c: float | None
    coldest_date: str | None
    mean_min_ground_c: float | None


class AnalyticsSummary(BaseModel):
    """Headline summary computed across the returned months."""

    model_config = ConfigDict(frozen=True)

    high_nights_12m: int
    worst_month: str | None
    coldest_c: float | None
    coldest_date: str | None
    this_winter_vs_last_pct: float | None
    first_frost_date: str | None = None
    last_frost_date: str | None = None
    longest_high_run: int = 0


class AnalyticsResponse(BaseModel):
    """Response payload for GET /households/{id}/analytics?months=12."""

    model_config = ConfigDict(frozen=True)

    nights: list[HistoryNight]
    months: list[MonthlyFrostStat]
    summary: AnalyticsSummary
    threshold_c: float
    crop: str
    data_source: Literal["recomputed"] = "recomputed"
    note: str


def parse_analytics_months(raw: str | None) -> int:
    """Validate optional ``months`` query parameter as integer in [1, 12]."""
    if raw is None:
        return DEFAULT_ANALYTICS_MONTHS
    cleaned = raw.strip()
    if not _STRICT_INT_RE.match(cleaned):
        raise ValueError("months must be an integer between 1 and 12")
    value = int(cleaned)
    if value < MIN_ANALYTICS_MONTHS or value > MAX_ANALYTICS_MONTHS:
        raise ValueError("months must be between 1 and 12")
    return value


def month_keys_ending_at(end_anchor: date, months: int) -> tuple[str, ...]:
    """Return ``months`` YYYY-MM strings in ascending order ending at ``end_anchor``."""
    year = end_anchor.year
    month = end_anchor.month
    keys: list[str] = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    keys.reverse()
    return tuple(keys)


def month_date_bounds(month_key: str) -> tuple[date, date]:
    """Return first and last calendar date (inclusive) for ``YYYY-MM``."""
    year_s, month_s = month_key.split("-", 1)
    year, month = int(year_s), int(month_s)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def compute_period_change_pct(
    current_high: int,
    current_total: int,
    prior_high: int,
    prior_total: int,
) -> float | None:
    """Compute percentage change between two periods ONLY when both have >= 60 nights."""
    if current_total < MIN_COMPARISON_NIGHTS or prior_total < MIN_COMPARISON_NIGHTS:
        return None
    if prior_high == 0:
        return None
    return round(((current_high - prior_high) / prior_high) * 100.0, 1)


def _aggregate_night_points(
    points_by_anchor: Mapping[date, Sequence[HourlyPoint]],
    *,
    month_key: str,
    crops: Sequence[CropClass],
    field_position: FieldPosition,
    config: ThresholdsConfig,
) -> tuple[MonthlyFrostStat, list[tuple[date, RiskLevel]]]:
    """Aggregate one calendar month of anchor dates using the pure ``assess_night`` engine."""
    nights_high = 0
    nights_watch = 0
    nights_total = 0
    coldest_c: float | None = None
    coldest_date: str | None = None
    ground_mins: list[float] = []
    daily_levels: list[tuple[date, RiskLevel]] = []

    for anchor in sorted(points_by_anchor.keys()):
        if anchor.strftime("%Y-%m") != month_key:
            continue
        pts = tuple(points_by_anchor[anchor])
        if not pts:
            continue
        assessment = assess_night(
            pts,
            anchor_date=anchor,
            crops=tuple(crops),
            config=config,
            field_position=field_position,
        )
        if assessment.level == RiskLevel.INSUFFICIENT_DATA:
            continue
        nights_total += 1
        daily_levels.append((anchor, assessment.level))
        if assessment.level == RiskLevel.HIGH:
            nights_high += 1
        elif assessment.level == RiskLevel.WATCH:
            nights_watch += 1
        if assessment.t_ground_c is not None:
            g = float(assessment.t_ground_c)
            ground_mins.append(g)
            if coldest_c is None or g < coldest_c:
                coldest_c = g
                coldest_date = anchor.isoformat()

    mean_min = round(sum(ground_mins) / len(ground_mins), 1) if ground_mins else None
    coldest_rounded = round(coldest_c, 1) if coldest_c is not None else None
    stat = MonthlyFrostStat(
        month=month_key,
        nights_high=nights_high,
        nights_watch=nights_watch,
        nights_total=nights_total,
        coldest_c=coldest_rounded,
        coldest_date=coldest_date,
        mean_min_ground_c=mean_min,
    )
    return stat, daily_levels


def aggregate_analytics(
    *,
    recent_nights: Sequence[HistoryNight],
    month_keys: Sequence[str],
    cached_months: Mapping[str, MonthlyFrostStat],
    raw_points_by_anchor: Mapping[date, Sequence[HourlyPoint]],
    crops: Sequence[CropClass],
    field_position: FieldPosition,
    config: ThresholdsConfig,
    partial_data: bool = False,
    prior_winter_high: int = 0,
    prior_winter_total: int = 0,
) -> AnalyticsResponse:
    """Build deterministic AnalyticsResponse combining 14-night history and monthly aggregates."""
    effective_crops = tuple(crops) if crops else (CropClass.SENSITIVE,)
    threshold_c = float(min(config.crop_thresholds_c[c] for c in effective_crops))
    crop_label = effective_crops[0].value

    months_out: list[MonthlyFrostStat] = []
    all_daily: list[tuple[date, RiskLevel]] = []

    for mk in month_keys:
        if mk in cached_months:
            months_out.append(cached_months[mk])
            continue
        stat, daily = _aggregate_night_points(
            raw_points_by_anchor,
            month_key=mk,
            crops=effective_crops,
            field_position=field_position,
            config=config,
        )
        if stat.nights_total > 0:
            months_out.append(stat)
            all_daily.extend(daily)

    all_daily.sort(key=lambda pair: pair[0])

    high_nights_12m = sum(m.nights_high for m in months_out)
    worst_month: str | None = None
    worst_high = 0
    for m in months_out:
        if m.nights_high > worst_high:
            worst_high = m.nights_high
            worst_month = m.month

    coldest_c: float | None = None
    coldest_date: str | None = None
    for m in months_out:
        if m.coldest_c is None:
            continue
        if coldest_c is None or m.coldest_c < coldest_c:
            coldest_c = m.coldest_c
            coldest_date = m.coldest_date

    # First & last frost-risk dates + longest consecutive HIGH run from uncached daily series.
    high_dates = [d for d, lvl in all_daily if lvl == RiskLevel.HIGH]
    first_frost = high_dates[0].isoformat() if high_dates else None
    last_frost = high_dates[-1].isoformat() if high_dates else None
    longest_run = 0
    current_run = 0
    prev_date: date | None = None
    for d in high_dates:
        if prev_date is not None and d == prev_date + timedelta(days=1):
            current_run += 1
        else:
            current_run = 1
        if current_run > longest_run:
            longest_run = current_run
        prev_date = d

    total_nights = sum(m.nights_total for m in months_out)
    vs_last = compute_period_change_pct(
        high_nights_12m, total_nights, prior_winter_high, prior_winter_total
    )

    return AnalyticsResponse(
        nights=list(recent_nights),
        months=months_out,
        summary=AnalyticsSummary(
            high_nights_12m=high_nights_12m,
            worst_month=worst_month,
            coldest_c=coldest_c,
            coldest_date=coldest_date,
            this_winter_vs_last_pct=vs_last,
            first_frost_date=first_frost,
            last_frost_date=last_frost,
            longest_high_run=longest_run,
        ),
        threshold_c=threshold_c,
        crop=crop_label,
        data_source="recomputed",
        note=ANALYTICS_PARTIAL_NOTE if partial_data else ANALYTICS_NOTE,
    )


def group_points_by_ist_anchor(points: Sequence[HourlyPoint]) -> dict[date, list[HourlyPoint]]:
    """Bucket hourly points by night anchor date (hours >= 22 belong to same day; < 7 to prev)."""
    from hoarfrost.domain.timeutil import IST

    buckets: dict[date, list[HourlyPoint]] = defaultdict(list)
    for pt in points:
        ist_dt = pt.time.astimezone(IST)
        if ist_dt.hour >= 22:
            buckets[ist_dt.date()].append(pt)
        elif ist_dt.hour < 7:
            buckets[ist_dt.date() - timedelta(days=1)].append(pt)
    return dict(buckets)
