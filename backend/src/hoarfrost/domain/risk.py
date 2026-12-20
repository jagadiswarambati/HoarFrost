"""Transparent rule-based heuristic frost risk engine (pure domain code).

This module is a heuristic estimator, NOT a validated agronomic model.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from hoarfrost.domain.config import ThresholdsConfig
from hoarfrost.domain.models import (
    Assessment,
    CropAssessment,
    CropClass,
    FieldPosition,
    HourlyPoint,
    RiskLevel,
)
from hoarfrost.domain.timeutil import in_night_window, night_window, to_ist

RULES_VERSION = "1.0.0"
MAX_SITE_ADJUST_C = 2.0

_SEVERITY_RANK: dict[RiskLevel, int] = {
    RiskLevel.INSUFFICIENT_DATA: -1,
    RiskLevel.LOW: 0,
    RiskLevel.WATCH: 1,
    RiskLevel.HIGH: 2,
}


def radiative_cooling_c(
    cloud_cover_pct: float,
    wind_ms: float,
    *,
    coeff_a_c: float,
    wind_scale_b_ms: float,
) -> float:
    """Compute clear-sky calm radiative cooling drop in °C.

    Formula: ``delta_rad = A * (1 - cloud/100) * max(0, 1 - wind/B)``
    Units: ``cloud_cover_pct`` in %, ``wind_ms`` and ``wind_scale_b_ms`` in m/s,
    ``coeff_a_c`` and return value in °C.
    """
    cloud_factor = max(0.0, min(1.0, 1.0 - cloud_cover_pct / 100.0))
    wind_factor = max(0.0, 1.0 - wind_ms / wind_scale_b_ms)
    return coeff_a_c * cloud_factor * wind_factor


def estimate_ground_temp_c(
    temp_2m_c: float,
    cloud_cover_pct: float,
    wind_ms: float,
    *,
    coeff_a_c: float,
    wind_scale_b_ms: float,
    site_adjust_c: float = 0.0,
) -> float:
    """Estimate ground temperature in °C from 2 m air temperature, cloud, wind, and micro-site.

    Units: temperatures and ``site_adjust_c`` (bounded ``[0.0, 2.0]``) in °C,
    ``cloud_cover_pct`` in %, ``wind_ms`` and ``wind_scale_b_ms`` in m/s.
    """
    if not (0.0 <= site_adjust_c <= MAX_SITE_ADJUST_C):
        raise ValueError(f"site_adjust_c must be between 0.0 and {MAX_SITE_ADJUST_C} °C")
    delta_rad = radiative_cooling_c(
        cloud_cover_pct,
        wind_ms,
        coeff_a_c=coeff_a_c,
        wind_scale_b_ms=wind_scale_b_ms,
    )
    return temp_2m_c - delta_rad - site_adjust_c


def classify_level(
    t_ground_c: float,
    threshold_c: float,
    *,
    watch_margin_c: float = 1.5,
) -> RiskLevel:
    """Classify heuristic frost risk level using unrounded °C values.

    HIGH if ``t_ground_c <= threshold_c``; WATCH if ``<= threshold_c + watch_margin_c``; else LOW.
    """
    if t_ground_c <= threshold_c:
        return RiskLevel.HIGH
    if t_ground_c <= threshold_c + watch_margin_c:
        return RiskLevel.WATCH
    return RiskLevel.LOW


def _site_adjustment_c(field_position: FieldPosition, config: ThresholdsConfig) -> float:
    if field_position == FieldPosition.FLAT:
        return 0.0
    return min(MAX_SITE_ADJUST_C, config.low_lying_adjust_c)


def _unique_window_hours(
    points: Sequence[HourlyPoint], window_start: datetime, window_end: datetime
) -> list[HourlyPoint]:
    by_ist_time: dict[datetime, HourlyPoint] = {}
    for point in points:
        if not in_night_window(point.time, window_start, window_end):
            continue
        ts = to_ist(point.time)
        if ts not in by_ist_time:
            by_ist_time[ts] = point
    return [by_ist_time[k] for k in sorted(by_ist_time)]


def _is_usable(point: HourlyPoint) -> bool:
    return (
        point.temp_2m_c is not None
        and point.cloud_cover_pct is not None
        and point.wind_ms is not None
    )


def assess_night(
    points: Sequence[HourlyPoint],
    *,
    anchor_date: date,
    crops: Sequence[CropClass],
    config: ThresholdsConfig,
    field_position: FieldPosition = FieldPosition.FLAT,
) -> Assessment:
    """Assess tonight's heuristic ground-frost risk for a household's night window.

    All comparisons use unrounded °C values. Fewer than ``config.min_usable_hours``
    distinct usable hours inside the 22:00-07:00 IST window returns ``INSUFFICIENT_DATA``.
    """
    window_start, window_end = night_window(anchor_date)
    window_points = _unique_window_hours(points, window_start, window_end)
    usable = [p for p in window_points if _is_usable(p)]
    unique_crops = list(dict.fromkeys(crops))
    frost_module_active = len(unique_crops) > 0

    if len(usable) < config.min_usable_hours:
        return Assessment(
            level=RiskLevel.INSUFFICIENT_DATA,
            worst_hour=None,
            t_ground_c=None,
            t_2m_c=None,
            cloud_pct=None,
            wind_ms=None,
            dew_point_c=None,
            threshold_c=None,
            margin_c=None,
            uncertain=False,
            visible_frost_likely=False,
            cold_risk=False,
            frost_module_active=frost_module_active,
            usable_hours=len(usable),
            window_start=window_start,
            window_end=window_end,
            per_crop=(),
            inputs=tuple(window_points),
            rules_version=RULES_VERSION,
            params_version=config.params_version,
        )

    site_adjust_c = _site_adjustment_c(field_position, config)
    scored: list[tuple[float, datetime, HourlyPoint]] = []
    for p in usable:
        assert p.temp_2m_c is not None
        assert p.cloud_cover_pct is not None
        assert p.wind_ms is not None
        t_ground = estimate_ground_temp_c(
            p.temp_2m_c,
            p.cloud_cover_pct,
            p.wind_ms,
            coeff_a_c=config.rad_coeff_a_c,
            wind_scale_b_ms=config.wind_scale_b_ms,
            site_adjust_c=site_adjust_c,
        )
        scored.append((t_ground, to_ist(p.time), p))

    worst_t_ground, worst_time, worst_point = min(scored, key=lambda item: (item[0], item[1]))
    min_t2m = min(p.temp_2m_c for p in usable if p.temp_2m_c is not None)

    if not frost_module_active:
        cold_risk = min_t2m <= max(config.calf_trigger_c, config.heater_trigger_c)
        return Assessment(
            level=RiskLevel.LOW,
            worst_hour=worst_time,
            t_ground_c=worst_t_ground,
            t_2m_c=worst_point.temp_2m_c,
            cloud_pct=worst_point.cloud_cover_pct,
            wind_ms=worst_point.wind_ms,
            dew_point_c=worst_point.dew_point_c,
            threshold_c=None,
            margin_c=None,
            uncertain=False,
            visible_frost_likely=False,
            cold_risk=cold_risk,
            frost_module_active=False,
            usable_hours=len(usable),
            window_start=window_start,
            window_end=window_end,
            per_crop=(),
            inputs=tuple(window_points),
            rules_version=RULES_VERSION,
            params_version=config.params_version,
        )

    per_crop: list[CropAssessment] = []
    any_cold_risk = False
    for crop in unique_crops:
        threshold_c = config.crop_thresholds_c[crop]
        margin_c = worst_t_ground - threshold_c
        if min_t2m > threshold_c + config.warm_night_offset_c:
            crop_level = RiskLevel.LOW
            uncertain = False
            visible_frost = False
        else:
            any_cold_risk = True
            crop_level = classify_level(
                worst_t_ground, threshold_c, watch_margin_c=config.watch_margin_c
            )
            uncertain = abs(margin_c) < config.uncertainty_band_c
            visible_frost = (
                crop_level == RiskLevel.HIGH
                and worst_point.dew_point_c is not None
                and worst_point.dew_point_c <= 0.0
            )
        per_crop.append(
            CropAssessment(
                crop=crop,
                threshold_c=threshold_c,
                level=crop_level,
                margin_c=margin_c,
                uncertain=uncertain,
                visible_frost_likely=visible_frost,
            )
        )

    overall = max(per_crop, key=lambda item: (_SEVERITY_RANK[item.level], item.threshold_c))
    return Assessment(
        level=overall.level,
        worst_hour=worst_time,
        t_ground_c=worst_t_ground,
        t_2m_c=worst_point.temp_2m_c,
        cloud_pct=worst_point.cloud_cover_pct,
        wind_ms=worst_point.wind_ms,
        dew_point_c=worst_point.dew_point_c,
        threshold_c=overall.threshold_c,
        margin_c=overall.margin_c,
        uncertain=overall.uncertain,
        visible_frost_likely=overall.visible_frost_likely,
        cold_risk=any_cold_risk,
        frost_module_active=True,
        usable_hours=len(usable),
        window_start=window_start,
        window_end=window_end,
        per_crop=tuple(per_crop),
        inputs=tuple(window_points),
        rules_version=RULES_VERSION,
        params_version=config.params_version,
    )
