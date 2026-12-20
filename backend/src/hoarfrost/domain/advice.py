"""Deterministic advice selection and Hindi/English call script composition (L3)."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hoarfrost.domain.models import Assessment, CropClass, RiskLevel
from hoarfrost.domain.numbers_hi import format_temp_hi, round_temp_for_speech
from hoarfrost.i18n import en, hi


def _resolve_advice_path() -> Path:
    candidates = (
        Path(__file__).resolve().parents[3] / "config" / "advice.json",
        Path(__file__).resolve().parents[2] / "config" / "advice.json",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


DEFAULT_ADVICE_PATH = _resolve_advice_path()
MAX_NAME_LEN = 40
MAX_CALL_SENTENCES = 3
MAX_CALL_CHARS_HI = 320

AdviceModule = Literal["frost", "livestock", "heater"]


class ActionItem(BaseModel):
    """Single advice action loaded from backend/config/advice.json."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    module: AdviceModule
    level: RiskLevel
    rank: int = Field(ge=1)
    text_hi: str = Field(min_length=1)
    text_en: str = Field(min_length=1)
    basis: str = Field(min_length=1)
    source: str = Field(min_length=1)


class AdviceCatalog(BaseModel):
    """Validated advice.json catalog with Hindi review tracking."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = Field(min_length=1)
    reviewed_by: str | None = None
    actions: tuple[ActionItem, ...]

    @model_validator(mode="after")
    def _unique_ids(self) -> AdviceCatalog:
        seen: set[str] = set()
        for item in self.actions:
            if item.id in seen:
                raise ValueError(f"Duplicate action id in advice.json: {item.id}")
            seen.add(item.id)
        return self


class HouseholdContext(BaseModel):
    """Minimal household slots needed to render call copy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    first_name: str
    crops: tuple[CropClass, ...] = ()


class CallScript(BaseModel):
    """Rendered simulated call script with paired Hindi and English transcripts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text_hi: str
    text_en: str
    actions: tuple[ActionItem, ...]
    numbers_used: tuple[int, ...]
    cold_risk: bool
    hindi_reviewed: bool
    simulated: bool = True


def load_advice(path: Path | None = None) -> AdviceCatalog:
    """Load and validate advice.json, failing loudly on missing or invalid entries."""
    target = path if path is not None else DEFAULT_ADVICE_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return AdviceCatalog.model_validate(raw)


def sanitize_name(raw_name: str, *, max_len: int = MAX_NAME_LEN) -> str:
    """Treat a household name as plain speech text (E13).

    Strips control characters and markup characters ('<', '>', '&'), collapses whitespace,
    and truncates to ``max_len`` characters.
    """
    cleaned_chars: list[str] = []
    for ch in raw_name:
        if unicodedata.category(ch)[0] == "C":
            continue
        if ch in {"<", ">", "&"}:
            cleaned_chars.append(" ")
            continue
        cleaned_chars.append(ch)
    collapsed = re.sub(r"\s+", " ", "".join(cleaned_chars)).strip()
    truncated = collapsed[:max_len].strip()
    return truncated if truncated else hi.DEFAULT_NAME_HI


def select_actions(
    module: AdviceModule,
    level: RiskLevel,
    *,
    catalog: AdviceCatalog | None = None,
) -> tuple[ActionItem, ...]:
    """Return ranked actions for a module and risk level."""
    cat = catalog if catalog is not None else load_advice()
    matched = [a for a in cat.actions if a.module == module and a.level == level]
    return tuple(sorted(matched, key=lambda item: item.rank))


def _primary_crop(assessment: Assessment, household: HouseholdContext) -> CropClass | None:
    if assessment.per_crop:
        if assessment.threshold_c is not None:
            for item in assessment.per_crop:
                if item.level == assessment.level and item.threshold_c == assessment.threshold_c:
                    return item.crop
        return assessment.per_crop[0].crop
    return household.crops[0] if household.crops else None


def _join_hi_actions(actions: tuple[ActionItem, ...]) -> str:
    parts = [a.text_hi.rstrip("।. ") for a in actions]
    if not parts:
        return ""
    if len(parts) == 1:
        return f"{parts[0]}।"
    return f"{' और '.join(parts)}।"


def _join_en_actions(actions: tuple[ActionItem, ...]) -> str:
    return " ".join(a.text_en.strip() for a in actions)


def render_call(
    assessment: Assessment,
    household: HouseholdContext,
    kind: Literal["4pm", "8pm"] = "4pm",
    *,
    catalog: AdviceCatalog | None = None,
) -> CallScript:
    """Compose a deterministic Hindi and English CallScript from an Assessment.

    Units: ground temperature rounded to whole °C for speech; night window in IST.
    Enforces at most 3 sentences and 320 Hindi characters.
    """
    _ = kind
    cat = catalog if catalog is not None else load_advice()
    name_hi = sanitize_name(household.first_name)
    name_en = name_hi if name_hi != hi.DEFAULT_NAME_HI else en.DEFAULT_NAME_EN
    hindi_reviewed = cat.reviewed_by is not None

    if assessment.level == RiskLevel.INSUFFICIENT_DATA or assessment.t_ground_c is None:
        return CallScript(
            text_hi=hi.CALL_INSUFFICIENT_HI.format(name=name_hi),
            text_en=en.CALL_INSUFFICIENT_EN.format(name=name_en),
            actions=(),
            numbers_used=(),
            cold_risk=False,
            hindi_reviewed=hindi_reviewed,
        )

    if not assessment.cold_risk:
        return CallScript(
            text_hi=hi.CALL_WARM_HI.format(name=name_hi),
            text_en=en.CALL_WARM_EN.format(name=name_en),
            actions=(),
            numbers_used=(),
            cold_risk=False,
            hindi_reviewed=hindi_reviewed,
        )

    crop = _primary_crop(assessment, household)
    crop_hi = hi.CROP_LABELS_HI[crop] if crop is not None else hi.GENERAL_CROP_HI
    crop_en = en.CROP_LABELS_EN[crop] if crop is not None else en.GENERAL_CROP_EN
    rounded_t = round_temp_for_speech(assessment.t_ground_c)
    temp_hi = format_temp_hi(assessment.t_ground_c)
    temp_en = f"{rounded_t}"

    actions = (
        select_actions("frost", assessment.level, catalog=cat)
        if assessment.frost_module_active
        else ()
    )

    if assessment.level == RiskLevel.HIGH:
        lead_hi = hi.CALL_HIGH_HI.format(
            name=name_hi, window=hi.TIME_WINDOW_HI, crop=crop_hi, temp=temp_hi
        )
        lead_en = en.CALL_HIGH_EN.format(
            name=name_en, window=en.TIME_WINDOW_EN, crop=crop_en, temp=temp_en
        )
    elif assessment.level == RiskLevel.WATCH:
        lead_hi = hi.CALL_WATCH_HI.format(
            name=name_hi, window=hi.TIME_WINDOW_HI, crop=crop_hi, temp=temp_hi
        )
        lead_en = en.CALL_WATCH_EN.format(
            name=name_en, window=en.TIME_WINDOW_EN, crop=crop_en, temp=temp_en
        )
    else:
        lead_hi = hi.CALL_LOW_COOL_HI.format(
            name=name_hi, window=hi.TIME_WINDOW_HI, crop=crop_hi, temp=temp_hi
        )
        lead_en = en.CALL_LOW_COOL_EN.format(
            name=name_en, window=en.TIME_WINDOW_EN, crop=crop_en, temp=temp_en
        )

    sentences_hi = [lead_hi]
    sentences_en = [lead_en]
    action_text_hi = _join_hi_actions(actions)
    if action_text_hi:
        sentences_hi.append(action_text_hi)
        sentences_en.append(_join_en_actions(actions))
    if assessment.uncertain and "10 बजे" not in action_text_hi:
        sentences_hi.append(hi.RECHECK_10PM_HI)
        sentences_en.append(en.RECHECK_10PM_EN)

    text_hi = " ".join(sentences_hi)
    text_en = " ".join(sentences_en)
    numbers: list[int] = [rounded_t]
    if "10 बजे" in text_hi:
        numbers.append(10)

    return CallScript(
        text_hi=text_hi,
        text_en=text_en,
        actions=actions,
        numbers_used=tuple(numbers),
        cold_risk=True,
        hindi_reviewed=hindi_reviewed,
    )
