"""Unit and Hypothesis property tests for the pure frost risk engine (E3, E4, E9-E12)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint, RiskLevel
from hoarfrost.domain.risk import (
    assess_night,
    classify_level,
    estimate_ground_temp_c,
    radiative_cooling_c,
)
from hoarfrost.domain.timeutil import night_window
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

ANCHOR = date(2026, 12, 20)
_SEVERITY = {
    RiskLevel.LOW: 0,
    RiskLevel.WATCH: 1,
    RiskLevel.HIGH: 2,
}


def _make_night(
    *,
    temp_2m_c: float | None = 3.5,
    dew_point_c: float | None = -0.5,
    cloud_cover_pct: float | None = 0.0,
    wind_ms: float | None = 0.0,
    hours: int = 9,
    anchor: date = ANCHOR,
) -> list[HourlyPoint]:
    start, _ = night_window(anchor)
    return [
        HourlyPoint(
            time=start + timedelta(hours=i),
            temp_2m_c=temp_2m_c,
            dew_point_c=dew_point_c,
            cloud_cover_pct=cloud_cover_pct,
            wind_ms=wind_ms,
        )
        for i in range(hours)
    ]


def test_hourly_point_rejects_naive_and_impossible_values() -> None:
    start, _ = night_window(ANCHOR)
    with pytest.raises(ValidationError):
        HourlyPoint(time=datetime(2026, 12, 20, 22, 0), temp_2m_c=2.0)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, wind_ms=60.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, wind_ms=-0.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, temp_2m_c=60.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, temp_2m_c=-60.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, cloud_cover_pct=100.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, cloud_cover_pct=-0.1)
    with pytest.raises(ValidationError):
        HourlyPoint(time=start, temp_2m_c=float("nan"))


@pytest.mark.parametrize(
    ("temp_2m", "cloud", "wind", "dew", "expected_ground", "expected_level", "visible_frost"),
    [
        # Clear, calm: delta_rad = 3.0 -> t_ground = 0.5 <= 1.0 (HIGH, dew <= 0)
        (3.5, 0.0, 0.0, -0.5, 0.5, RiskLevel.HIGH, True),
        # Clear, calm, dry air (dew > 0): HIGH, visible_frost_likely False
        (3.5, 0.0, 0.0, 1.0, 0.5, RiskLevel.HIGH, False),
        # Overcast: delta_rad = 0.0 -> t_ground = 3.5 > 2.5 (LOW)
        (3.5, 100.0, 0.0, -1.0, 3.5, RiskLevel.LOW, False),
        # Windy (>= 4 m/s): delta_rad = 0.0 -> t_ground = 3.5 (LOW)
        (3.5, 0.0, 4.0, -1.0, 3.5, RiskLevel.LOW, False),
        # Windy beyond B (6 m/s): clamped at 0 cooling -> t_ground = 3.5
        (3.5, 0.0, 6.0, -1.0, 3.5, RiskLevel.LOW, False),
        # Exact HIGH boundary (t_ground == threshold == 1.0) (E11)
        (4.0, 0.0, 0.0, 0.0, 1.0, RiskLevel.HIGH, True),
        # Just above HIGH boundary -> WATCH
        (4.0001, 0.0, 0.0, 0.0, 1.0001, RiskLevel.WATCH, False),
        # Exact WATCH boundary (t_ground == threshold + 1.5 == 2.5) (E11)
        (5.5, 0.0, 0.0, 0.0, 2.5, RiskLevel.WATCH, False),
        # Just above WATCH boundary -> LOW
        (5.5001, 0.0, 0.0, 0.0, 2.5001, RiskLevel.LOW, False),
    ],
)
def test_risk_example_table(
    temp_2m: float,
    cloud: float,
    wind: float,
    dew: float,
    expected_ground: float,
    expected_level: RiskLevel,
    visible_frost: bool,
) -> None:
    cfg = load_thresholds()
    result = assess_night(
        _make_night(temp_2m_c=temp_2m, cloud_cover_pct=cloud, wind_ms=wind, dew_point_c=dew),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
    )
    assert result.level == expected_level
    assert result.t_ground_c == pytest.approx(expected_ground)
    assert result.visible_frost_likely is visible_frost
    assert result.frost_module_active is True
    assert result.usable_hours == 9


def test_insufficient_data_when_fewer_than_6_usable_hours() -> None:
    cfg = load_thresholds()
    start, _ = night_window(ANCHOR)
    points = _make_night(hours=5)
    # Add 4 more hours missing cloud or wind or temp — still only 5 usable
    points.extend(
        [
            HourlyPoint(
                time=start + timedelta(hours=5), temp_2m_c=None, cloud_cover_pct=0.0, wind_ms=0.0
            ),
            HourlyPoint(
                time=start + timedelta(hours=6), temp_2m_c=2.0, cloud_cover_pct=None, wind_ms=0.0
            ),
            HourlyPoint(
                time=start + timedelta(hours=7), temp_2m_c=2.0, cloud_cover_pct=0.0, wind_ms=None
            ),
            HourlyPoint(time=start + timedelta(hours=8)),
        ]
    )
    res = assess_night(points, anchor_date=ANCHOR, crops=[CropClass.SENSITIVE], config=cfg)
    assert res.level == RiskLevel.INSUFFICIENT_DATA
    assert res.usable_hours == 5
    assert res.t_ground_c is None
    assert res.worst_hour is None
    assert res.cold_risk is False


def test_duplicate_hour_timestamps_do_not_inflate_usable_hours() -> None:
    cfg = load_thresholds()
    start, _ = night_window(ANCHOR)
    # 6 entries but only 2 distinct hours -> INSUFFICIENT_DATA
    points = [
        HourlyPoint(time=start, temp_2m_c=1.0, cloud_cover_pct=0.0, wind_ms=0.0) for _ in range(3)
    ] + [
        HourlyPoint(
            time=start + timedelta(hours=1), temp_2m_c=1.0, cloud_cover_pct=0.0, wind_ms=0.0
        )
        for _ in range(3)
    ]
    res = assess_night(points, anchor_date=ANCHOR, crops=[CropClass.SENSITIVE], config=cfg)
    assert res.level == RiskLevel.INSUFFICIENT_DATA
    assert res.usable_hours == 2


def test_exact_6_usable_hours_is_sufficient() -> None:
    cfg = load_thresholds()
    res = assess_night(
        _make_night(temp_2m_c=3.0, cloud_cover_pct=0.0, wind_ms=0.0, hours=6),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
    )
    assert res.level == RiskLevel.HIGH
    assert res.usable_hours == 6


def test_uncertain_flag_within_one_degree_of_threshold() -> None:
    cfg = load_thresholds()
    # t_ground = 4.9 - 3.0 = 1.9; abs(1.9 - 1.0) = 0.9 < 1.0 -> uncertain True
    res_close = assess_night(
        _make_night(temp_2m_c=4.9, cloud_cover_pct=0.0, wind_ms=0.0),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
    )
    assert res_close.uncertain is True
    # t_ground = 5.0 - 3.0 = 2.0; abs(2.0 - 1.0) = 1.0 -> uncertain False (strict <)
    res_edge = assess_night(
        _make_night(temp_2m_c=5.0, cloud_cover_pct=0.0, wind_ms=0.0),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
    )
    assert res_edge.uncertain is False


def test_warm_night_sets_low_and_cold_risk_false() -> None:
    cfg = load_thresholds()
    # sensitive threshold 1.0 + 6.0 = 7.0 -> min t2m 7.1 triggers warm night
    res = assess_night(
        _make_night(temp_2m_c=7.1, cloud_cover_pct=0.0, wind_ms=0.0, dew_point_c=5.0),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
    )
    assert res.level == RiskLevel.LOW
    assert res.cold_risk is False
    assert res.uncertain is False
    assert res.visible_frost_likely is False


def test_multi_crop_worst_decides_and_lists_all() -> None:
    cfg = load_thresholds()
    # t_ground = 3.5 - 3.0 = 0.5 -> sensitive (1.0): HIGH, moderate (0.0): WATCH, hardy (-2.0): LOW
    res = assess_night(
        _make_night(temp_2m_c=3.5, cloud_cover_pct=0.0, wind_ms=0.0, dew_point_c=-1.0),
        anchor_date=ANCHOR,
        crops=[CropClass.HARDY, CropClass.MODERATE, CropClass.SENSITIVE],
        config=cfg,
    )
    assert res.level == RiskLevel.HIGH
    by_crop = {c.crop: c for c in res.per_crop}
    assert len(by_crop) == 3
    assert by_crop[CropClass.SENSITIVE].level == RiskLevel.HIGH
    assert by_crop[CropClass.MODERATE].level == RiskLevel.WATCH
    assert by_crop[CropClass.HARDY].level == RiskLevel.LOW
    assert res.threshold_c == 1.0


def test_no_crops_disables_frost_module_but_keeps_temp_stats() -> None:
    cfg = load_thresholds()
    res = assess_night(
        _make_night(temp_2m_c=5.0, cloud_cover_pct=0.0, wind_ms=0.0, dew_point_c=1.0),
        anchor_date=ANCHOR,
        crops=[],
        config=cfg,
    )
    assert res.frost_module_active is False
    assert res.per_crop == ()
    assert res.level == RiskLevel.LOW
    assert res.threshold_c is None
    assert res.margin_c is None
    assert res.t_ground_c == pytest.approx(2.0)
    assert res.cold_risk is True  # min_t2m 5.0 <= heater_trigger_c 10.0

    warm_no_crop = assess_night(
        _make_night(temp_2m_c=15.0, cloud_cover_pct=0.0, wind_ms=0.0, dew_point_c=10.0),
        anchor_date=ANCHOR,
        crops=[],
        config=cfg,
    )
    assert warm_no_crop.cold_risk is False


def test_low_lying_field_position_makes_ground_colder_and_is_bounded() -> None:
    cfg = load_thresholds()
    flat = assess_night(
        _make_night(temp_2m_c=4.5, cloud_cover_pct=0.0, wind_ms=0.0),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
        field_position=FieldPosition.FLAT,
    )
    low = assess_night(
        _make_night(temp_2m_c=4.5, cloud_cover_pct=0.0, wind_ms=0.0),
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE],
        config=cfg,
        field_position=FieldPosition.LOW_LYING,
    )
    assert flat.t_ground_c == pytest.approx(1.5)
    assert low.t_ground_c == pytest.approx(0.5)
    assert flat.level == RiskLevel.WATCH
    assert low.level == RiskLevel.HIGH

    with pytest.raises(ValueError, match="site_adjust_c"):
        estimate_ground_temp_c(4.0, 0.0, 0.0, coeff_a_c=3.0, wind_scale_b_ms=4.0, site_adjust_c=2.5)
    with pytest.raises(ValueError, match="site_adjust_c"):
        estimate_ground_temp_c(
            4.0, 0.0, 0.0, coeff_a_c=3.0, wind_scale_b_ms=4.0, site_adjust_c=-0.1
        )


def test_worst_hour_selects_lowest_t_ground() -> None:
    cfg = load_thresholds()
    start, _ = night_window(ANCHOR)
    points = [
        HourlyPoint(
            time=start + timedelta(hours=i),
            temp_2m_c=1.0 if i == 4 else 5.0,
            dew_point_c=0.0,
            cloud_cover_pct=0.0,
            wind_ms=0.0,
        )
        for i in range(9)
    ]
    res = assess_night(points, anchor_date=ANCHOR, crops=[CropClass.SENSITIVE], config=cfg)
    assert res.worst_hour == start + timedelta(hours=4)
    assert res.t_ground_c == pytest.approx(-2.0)


@given(
    t2m=st.floats(min_value=-40.0, max_value=45.0, allow_nan=False, allow_infinity=False),
    cloud=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
    wind=st.floats(min_value=0.0, max_value=60.0, allow_nan=False, allow_infinity=False),
    site_adjust=st.floats(min_value=0.0, max_value=2.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=200)
def test_prop_ground_never_above_2m_temp(
    t2m: float, cloud: float, wind: float, site_adjust: float
) -> None:
    tg = estimate_ground_temp_c(
        t2m, cloud, wind, coeff_a_c=3.0, wind_scale_b_ms=4.0, site_adjust_c=site_adjust
    )
    assert tg <= t2m + 1e-12
    assert radiative_cooling_c(cloud, wind, coeff_a_c=3.0, wind_scale_b_ms=4.0) >= 0.0


@given(
    t2m=st.floats(min_value=-40.0, max_value=45.0, allow_nan=False, allow_infinity=False),
    c1=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
    c2=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
    wind=st.floats(min_value=0.0, max_value=60.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=200)
def test_prop_more_cloud_never_lowers_t_ground(
    t2m: float, c1: float, c2: float, wind: float
) -> None:
    lo, hi = (c1, c2) if c1 <= c2 else (c2, c1)
    g_lo = estimate_ground_temp_c(t2m, lo, wind, coeff_a_c=3.0, wind_scale_b_ms=4.0)
    g_hi = estimate_ground_temp_c(t2m, hi, wind, coeff_a_c=3.0, wind_scale_b_ms=4.0)
    assert g_hi >= g_lo - 1e-12


@given(
    t2m=st.floats(min_value=-40.0, max_value=45.0, allow_nan=False, allow_infinity=False),
    cloud=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
    w1=st.floats(min_value=0.0, max_value=60.0, allow_nan=False, allow_infinity=False),
    w2=st.floats(min_value=0.0, max_value=60.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=200)
def test_prop_more_wind_never_lowers_t_ground(
    t2m: float, cloud: float, w1: float, w2: float
) -> None:
    lo, hi = (w1, w2) if w1 <= w2 else (w2, w1)
    g_lo = estimate_ground_temp_c(t2m, cloud, lo, coeff_a_c=3.0, wind_scale_b_ms=4.0)
    g_hi = estimate_ground_temp_c(t2m, cloud, hi, coeff_a_c=3.0, wind_scale_b_ms=4.0)
    assert g_hi >= g_lo - 1e-12


@given(
    t_ground=st.floats(min_value=-20.0, max_value=20.0, allow_nan=False, allow_infinity=False),
    th1=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
    th2=st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=200)
def test_prop_level_monotone_in_threshold_and_deterministic(
    t_ground: float, th1: float, th2: float
) -> None:
    lo, hi = (th1, th2) if th1 <= th2 else (th2, th1)
    l_lo = classify_level(t_ground, lo)
    l_hi = classify_level(t_ground, hi)
    assert l_lo == classify_level(t_ground, lo)
    assert _SEVERITY[l_hi] >= _SEVERITY[l_lo]
