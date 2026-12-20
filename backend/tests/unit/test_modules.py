"""Unit tests for the extensible cold-night module registry (L10, E9, E10, H-5, H-6)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from hoarfrost.domain.advice import AdviceCatalog, load_advice
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.households import AnimalType, HeaterType
from hoarfrost.domain.models import CropClass, FieldPosition, HourlyPoint, RiskLevel
from hoarfrost.domain.modules import (
    ModuleInput,
    ModuleRegistry,
    ModuleResult,
    build_default_registry,
    evaluate_modules,
    min_window_t2m_c,
)
from hoarfrost.domain.risk import assess_night
from hoarfrost.domain.timeutil import IST, night_window

BANNED_TERMS_PATH = Path(__file__).resolve().parents[2] / "config" / "banned_terms.json"


def _make_points(
    anchor: date, temp_2m_c: float, cloud: float = 0.0, wind: float = 0.5
) -> tuple[HourlyPoint, ...]:
    start, _ = night_window(anchor)
    return tuple(
        HourlyPoint(
            time=start + timedelta(hours=i),
            temp_2m_c=temp_2m_c,
            dew_point_c=temp_2m_c - 2.0,
            cloud_cover_pct=cloud,
            wind_ms=wind,
        )
        for i in range(9)
    )


def _eval(
    *,
    temp_2m_c: float,
    crops: tuple[CropClass, ...],
    animals: tuple[AnimalType, ...],
    heater_type: HeaterType,
    kind: str,
    field_position: FieldPosition = FieldPosition.LOW_LYING,
) -> tuple[ModuleResult, ...]:
    anchor = date(2026, 12, 20)
    config = load_thresholds()
    catalog = load_advice()
    points = _make_points(anchor, temp_2m_c)
    assessment = assess_night(
        points,
        anchor_date=anchor,
        crops=crops,
        config=config,
        field_position=field_position,
    )
    inp = ModuleInput(
        assessment=assessment,
        crops=crops,
        animals=animals,
        heater_type=heater_type,
        kind="8pm" if kind == "8pm" else "4pm",
        config=config,
        min_t2m_c=min_window_t2m_c(assessment.inputs),
    )
    return evaluate_modules(inp, catalog)


@pytest.mark.parametrize(
    ("temp_2m_c", "crops", "animals", "heater_type", "kind", "expected_names"),
    [
        # Ramesh cold night 8pm -> frost + livestock + heater
        (
            3.0,
            (CropClass.SENSITIVE,),
            (AnimalType.CALF,),
            HeaterType.CHARCOAL,
            "8pm",
            ("frost", "livestock", "heater"),
        ),
        # Ramesh cold night 4pm -> frost + livestock (no heater until 8pm)
        (
            3.0,
            (CropClass.SENSITIVE,),
            (AnimalType.CALF,),
            HeaterType.CHARCOAL,
            "4pm",
            ("frost", "livestock"),
        ),
        # Coal and wood also trigger heater at 8pm
        (
            5.0,
            (CropClass.SENSITIVE,),
            (AnimalType.NONE,),
            HeaterType.COAL,
            "8pm",
            ("frost", "heater"),
        ),
        (
            5.0,
            (CropClass.SENSITIVE,),
            (AnimalType.NONE,),
            HeaterType.WOOD,
            "8pm",
            ("frost", "heater"),
        ),
        # Electric/gas heaters never trigger solid-fuel reminder
        (
            3.0,
            (CropClass.SENSITIVE,),
            (AnimalType.NONE,),
            HeaterType.ELECTRIC,
            "8pm",
            ("frost",),
        ),
        # Wheat-only household without animals or heater -> only frost
        (
            3.0,
            (CropClass.MODERATE,),
            (),
            HeaterType.NONE,
            "8pm",
            ("frost",),
        ),
        # No crops (E10) -> livestock and heater still activate on cold night
        (
            3.0,
            (),
            (AnimalType.CALF,),
            HeaterType.CHARCOAL,
            "8pm",
            ("livestock", "heater"),
        ),
        # Warm night (E9): sensitive threshold 1.0 + 6.0 = 7.0 -> min t2m 8.0 silences all modules
        (
            8.0,
            (CropClass.SENSITIVE,),
            (AnimalType.CALF,),
            HeaterType.CHARCOAL,
            "8pm",
            (),
        ),
        # Adult cattle only (no calf) does not activate calf module
        (
            3.0,
            (CropClass.SENSITIVE,),
            (AnimalType.CATTLE,),
            HeaterType.NONE,
            "4pm",
            ("frost",),
        ),
    ],
)
def test_module_activation_table(
    temp_2m_c: float,
    crops: tuple[CropClass, ...],
    animals: tuple[AnimalType, ...],
    heater_type: HeaterType,
    kind: str,
    expected_names: tuple[str, ...],
) -> None:
    results = _eval(
        temp_2m_c=temp_2m_c,
        crops=crops,
        animals=animals,
        heater_type=heater_type,
        kind=kind,
    )
    assert tuple(r.name for r in results) == expected_names


def test_registry_extensibility_with_dummy_module() -> None:
    registry = build_default_registry()

    def dummy_rule(inp: ModuleInput, catalog: AdviceCatalog) -> ModuleResult | None:
        _ = catalog
        if not inp.assessment.cold_risk:
            return None
        return ModuleResult(
            name="dummy",
            level=RiskLevel.WATCH,
            trigger_c=5.0,
            reason="Dummy extension rule fired.",
            actions=(),
        )

    registry.register("dummy", dummy_rule)
    assert registry.names == ("frost", "livestock", "heater", "dummy")

    anchor = date(2026, 12, 20)
    config = load_thresholds()
    catalog = load_advice()
    points = _make_points(anchor, 3.0)
    assessment = assess_night(
        points, anchor_date=anchor, crops=(CropClass.MODERATE,), config=config
    )
    inp = ModuleInput(
        assessment=assessment,
        crops=(CropClass.MODERATE,),
        animals=(),
        heater_type=HeaterType.NONE,
        kind="4pm",
        config=config,
        min_t2m_c=3.0,
    )
    results = evaluate_modules(inp, catalog, registry=registry)
    assert [r.name for r in results] == ["frost", "dummy"]


def test_registry_rejects_empty_name() -> None:
    registry = ModuleRegistry()
    with pytest.raises(ValueError):
        registry.register("   ", lambda inp, cat: None)


def test_new_livestock_and_heater_copy_has_no_banned_terms_and_is_sourced() -> None:
    catalog = load_advice()
    assert catalog.reviewed_by is None
    banned = json.loads(BANNED_TERMS_PATH.read_text(encoding="utf-8"))
    terms_en = [t.lower() for t in banned["terms_en"]]
    terms_hi = banned["terms_hi"]

    modules_present = {a.module for a in catalog.actions}
    assert {"frost", "livestock", "heater"} <= modules_present

    for action in catalog.actions:
        assert action.source.startswith("https://")
        assert action.basis.strip()
        en_lower = action.text_en.lower()
        for term in terms_en:
            assert f" {term} " not in f" {en_lower} ", f"Banned EN term {term!r} in {action.id}"
        for term in terms_hi:
            assert term not in action.text_hi, f"Banned HI term {term!r} in {action.id}"


def test_insufficient_data_silences_all_modules() -> None:
    anchor = date(2026, 12, 20)
    config = load_thresholds()
    catalog = load_advice()
    # Only 2 hours -> INSUFFICIENT_DATA
    start = datetime(2026, 12, 20, 22, 0, tzinfo=IST)
    points = (
        HourlyPoint(time=start, temp_2m_c=2.0, dew_point_c=-1.0, cloud_cover_pct=0.0, wind_ms=0.5),
        HourlyPoint(
            time=start + timedelta(hours=1),
            temp_2m_c=2.0,
            dew_point_c=-1.0,
            cloud_cover_pct=0.0,
            wind_ms=0.5,
        ),
    )
    assessment = assess_night(
        points, anchor_date=anchor, crops=(CropClass.SENSITIVE,), config=config
    )
    inp = ModuleInput(
        assessment=assessment,
        crops=(CropClass.SENSITIVE,),
        animals=(AnimalType.CALF,),
        heater_type=HeaterType.CHARCOAL,
        kind="8pm",
        config=config,
        min_t2m_c=min_window_t2m_c(assessment.inputs),
    )
    assert evaluate_modules(inp, catalog) == ()
