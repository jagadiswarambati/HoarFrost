"""Unit tests for advice selection, banned terms, name sanitization, and call scripts (L3)."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from hoarfrost.domain.advice import (
    MAX_CALL_CHARS_HI,
    MAX_CALL_SENTENCES,
    MAX_NAME_LEN,
    HouseholdContext,
    load_advice,
    render_call,
    sanitize_name,
    select_actions,
)
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.models import Assessment, CropClass, HourlyPoint, RiskLevel
from hoarfrost.domain.numbers_hi import round_temp_for_speech
from hoarfrost.domain.risk import assess_night
from hoarfrost.domain.timeutil import night_window

REPO_ROOT = Path(__file__).resolve().parents[3]
BANNED_TERMS_PATH = REPO_ROOT / "backend" / "config" / "banned_terms.json"
ANCHOR = date(2026, 12, 20)


def _assess(
    *,
    temp_2m_c: float = 3.5,
    cloud_cover_pct: float = 0.0,
    wind_ms: float = 0.0,
    dew_point_c: float = -0.5,
    hours: int = 9,
    crops: list[CropClass] | None = None,
) -> Assessment:
    cfg = load_thresholds()
    start, _ = night_window(ANCHOR)
    points = [
        HourlyPoint(
            time=start + timedelta(hours=i),
            temp_2m_c=temp_2m_c,
            dew_point_c=dew_point_c,
            cloud_cover_pct=cloud_cover_pct,
            wind_ms=wind_ms,
        )
        for i in range(hours)
    ]
    return assess_night(
        points,
        anchor_date=ANCHOR,
        crops=[CropClass.SENSITIVE] if crops is None else crops,
        config=cfg,
    )


def _devanagari_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    deva = [ch for ch in letters if "\u0900" <= ch <= "\u097f"]
    return len(deva) / len(letters)


def _sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[।.!?]+", text.strip()) if part.strip()])


def _assert_no_banned_terms(text: str) -> None:
    data = json.loads(BANNED_TERMS_PATH.read_text(encoding="utf-8"))
    lower = text.lower()
    for term in data["terms_en"]:
        if re.search(rf"\b{re.escape(term.lower())}\b", lower):
            raise AssertionError(f"Banned English term {term!r} found in: {text!r}")
    for term in data["terms_hi"]:
        if term in text:
            raise AssertionError(f"Banned Hindi term {term!r} found in: {text!r}")


def test_advice_catalog_schema_and_sources() -> None:
    catalog = load_advice()
    assert catalog.reviewed_by is None
    assert catalog.version
    ids = [action.id for action in catalog.actions]
    assert len(ids) == len(set(ids)), "Action ids must be unique"
    for action in catalog.actions:
        assert action.text_hi.strip()
        assert action.text_en.strip()
        assert action.source.strip(), f"Action {action.id} missing source (RULES.md H-6)"
        assert action.basis.strip(), f"Action {action.id} missing basis"
        _assert_no_banned_terms(action.text_hi)
        _assert_no_banned_terms(action.text_en)


def test_select_actions_frost_levels() -> None:
    high = select_actions("frost", RiskLevel.HIGH)
    assert [a.rank for a in high] == [1, 2]
    assert "irrigation" in high[0].text_en.lower()
    assert "cover" in high[1].text_en.lower()

    watch = select_actions("frost", RiskLevel.WATCH)
    assert len(watch) == 1
    assert "10 pm" in watch[0].text_en.lower()

    assert select_actions("frost", RiskLevel.LOW) == ()
    assert select_actions("frost", RiskLevel.INSUFFICIENT_DATA) == ()


@pytest.mark.parametrize(
    ("raw", "expected_contains"),
    [
        ("  रमेश  ", "रमेश"),
        ("Ramesh 🌱", "Ramesh 🌱"),
        ("<script>alert(1)</script>Ramesh", "Ramesh"),
        ("Ram & Shyam", "Ram"),
        ("a" * 200, "a" * MAX_NAME_LEN),
        ("\x00\x07  \n\t", "किसान जी"),
    ],
)
def test_sanitize_name_edge_cases(raw: str, expected_contains: str) -> None:
    cleaned = sanitize_name(raw)
    assert len(cleaned) <= MAX_NAME_LEN
    assert "<" not in cleaned
    assert ">" not in cleaned
    assert "&" not in cleaned
    assert expected_contains in cleaned


def test_render_call_high_watch_low_warm_and_insufficient() -> None:
    household = HouseholdContext(first_name="रमेश", crops=(CropClass.SENSITIVE,))

    scenarios = [
        ("high", _assess(temp_2m_c=3.5, cloud_cover_pct=0.0, wind_ms=0.0)),
        ("watch", _assess(temp_2m_c=4.9, cloud_cover_pct=0.0, wind_ms=0.0)),  # uncertain=True
        ("low_cool", _assess(temp_2m_c=6.0, cloud_cover_pct=0.0, wind_ms=0.0)),
        ("warm", _assess(temp_2m_c=15.0, cloud_cover_pct=0.0, wind_ms=0.0)),
        ("insufficient", _assess(hours=4)),
    ]

    for label, assessment in scenarios:
        script = render_call(assessment, household, "4pm")
        assert script.text_hi.strip(), f"{label}: empty Hindi"
        assert script.text_en.strip(), f"{label}: empty English"
        assert "{" not in script.text_hi and "}" not in script.text_hi
        assert "{" not in script.text_en and "}" not in script.text_en
        assert "<" not in script.text_hi and "&" not in script.text_hi
        assert "<" not in script.text_en and "&" not in script.text_en
        assert "-" not in script.text_hi and "\u2212" not in script.text_hi
        assert "\u00b0" not in script.text_hi
        assert len(script.text_hi) <= MAX_CALL_CHARS_HI, f"{label}: {len(script.text_hi)} chars"
        assert _sentence_count(script.text_hi) <= MAX_CALL_SENTENCES, f"{label}: too many sentences"
        assert _devanagari_ratio(script.text_hi) >= 0.7, f"{label}: low Devanagari ratio"
        assert script.hindi_reviewed is False
        assert script.simulated is True
        _assert_no_banned_terms(script.text_hi)
        _assert_no_banned_terms(script.text_en)

        if assessment.t_ground_c is not None and label not in {"warm", "insufficient"}:
            rounded = round_temp_for_speech(assessment.t_ground_c)
            assert abs(rounded) in script.numbers_used or rounded in script.numbers_used

        if label == "watch":
            assert "10" in script.text_hi and "10" in script.text_en
        if label == "warm":
            assert script.cold_risk is False
            assert "no cold risk" in script.text_en.lower()
            assert script.actions == ()
        if label == "insufficient":
            assert script.actions == ()
            assert (
                "not enough" in script.text_en.lower() or "insufficient" in script.text_en.lower()
            )


def test_render_call_sanitizes_hostile_and_long_names() -> None:
    assessment = _assess(temp_2m_c=3.5)
    for hostile in (
        "<script>alert('x')</script>Ram & Co",
        "अ" * 200,
        "  राम 🌱  ",
        "\x00\x1f<img src=x onerror=y>",
    ):
        script = render_call(assessment, HouseholdContext(first_name=hostile), "4pm")
        assert "<" not in script.text_hi and "&" not in script.text_hi
        assert "<" not in script.text_en and "&" not in script.text_en
        assert len(script.text_hi) <= MAX_CALL_CHARS_HI
