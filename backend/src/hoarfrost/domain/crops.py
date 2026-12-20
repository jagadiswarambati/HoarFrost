"""Schema-validated crop catalog and deterministic crop-suggestion engine (F5, FR-11, E66-E68)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hoarfrost.domain.config import ThresholdsConfig
from hoarfrost.domain.history import HistoryNight
from hoarfrost.domain.models import CropClass

SUGGESTIONS_DISCLAIMER = "Educational. Confirm with your local KVK or agriculture department."
_CLASS_RANK: dict[CropClass, int] = {
    CropClass.SENSITIVE: 0,
    CropClass.MODERATE: 1,
    CropClass.HARDY: 2,
}


def _resolve_crops_path() -> Path:
    candidates = (
        Path(__file__).resolve().parents[3] / "config" / "crops.json",
        Path(__file__).resolve().parents[2] / "config" / "crops.json",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


DEFAULT_CROPS_PATH = _resolve_crops_path()


class CropEntry(BaseModel):
    """Single crop definition from backend/config/crops.json (FR-11)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    name_en: str = Field(min_length=1)
    name_hi: str = Field(min_length=1)
    reviewed: bool
    frost_class: CropClass
    notes_en: str = Field(min_length=1)
    notes_hi: str = Field(min_length=1)
    source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_source(self) -> CropEntry:
        if self.source != "unreviewed" and not self.source.startswith("https://"):
            raise ValueError("Crop source must be an https:// URL or literal 'unreviewed'.")
        return self


class CropsCatalog(BaseModel):
    """Top-level validated crops.json catalog."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = Field(min_length=1)
    reviewed: bool
    crops: tuple[CropEntry, ...] = Field(min_length=8)

    @model_validator(mode="after")
    def _unique_ids(self) -> CropsCatalog:
        seen: set[str] = set()
        for crop in self.crops:
            if crop.id in seen:
                raise ValueError(f"Duplicate crop id in crops.json: {crop.id}")
            seen.add(crop.id)
        return self


class ExposedCropSuggestion(BaseModel):
    """Crop from the household's profile ranked by recent nights at/below its threshold."""

    model_config = ConfigDict(frozen=True)

    id: str
    name_en: str
    name_hi: str
    frost_class: CropClass | Literal["unknown"]
    nights_at_or_below_threshold: int
    threshold_c: float | None
    notes_en: str
    notes_hi: str
    source: str
    reviewed: bool


class ConsiderCropSuggestion(BaseModel):
    """Hardier crop class option sourced strictly from crops.json."""

    model_config = ConfigDict(frozen=True)

    id: str
    name_en: str
    name_hi: str
    frost_class: CropClass
    threshold_c: float
    notes_en: str
    notes_hi: str
    source: str
    reviewed: bool


class CropSuggestionsResponse(BaseModel):
    """Deterministic response payload for GET /households/{id}/suggestions."""

    model_config = ConfigDict(frozen=True)

    exposed: list[ExposedCropSuggestion]
    consider: list[ConsiderCropSuggestion]
    basis: str
    disclaimer: str


def load_crops(path: Path | None = None) -> CropsCatalog:
    """Load and validate crops.json, failing loudly on missing or invalid entries."""
    target = path if path is not None else DEFAULT_CROPS_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return CropsCatalog.model_validate(raw)


def _count_exposed_nights(nights: Sequence[HistoryNight], threshold_c: float) -> int:
    count = 0
    for night in nights:
        temp = night.ground_temp_c if night.ground_temp_c is not None else night.min_temp_c
        if temp is not None and temp <= threshold_c:
            count += 1
    return count


def compute_crop_suggestions(
    *,
    household_crops: Sequence[str],
    nights: Sequence[HistoryNight],
    config: ThresholdsConfig,
    catalog: CropsCatalog | None = None,
) -> CropSuggestionsResponse:
    """Deterministically rank exposed crops and shortlist hardier options from crops.json.

    Supports both ``CropClass`` strings (``sensitive``, ``moderate``, ``hardy``) as stored on
    ``HouseholdProfile`` and specific crop IDs from ``crops.json``. Unknown crop strings
    produce a friendly generic ``unreviewed`` entry (E68).
    """
    cat = catalog if catalog is not None else load_crops()
    by_id = {c.id: c for c in cat.crops}
    by_class: dict[CropClass, list[CropEntry]] = {
        CropClass.SENSITIVE: [],
        CropClass.MODERATE: [],
        CropClass.HARDY: [],
    }
    for entry in cat.crops:
        by_class[entry.frost_class].append(entry)

    exposed_entries: dict[str, ExposedCropSuggestion] = {}
    matched_classes: set[CropClass] = set()

    for raw_crop in household_crops:
        token = str(raw_crop).strip().lower()
        if not token:
            continue
        if token in _CLASS_MAP:
            cls = _CLASS_MAP[token]
            matched_classes.add(cls)
            threshold = float(config.crop_thresholds_c[cls])
            hits = _count_exposed_nights(nights, threshold)
            for entry in by_class[cls]:
                exposed_entries[entry.id] = ExposedCropSuggestion(
                    id=entry.id,
                    name_en=entry.name_en,
                    name_hi=entry.name_hi,
                    frost_class=entry.frost_class,
                    nights_at_or_below_threshold=hits,
                    threshold_c=threshold,
                    notes_en=entry.notes_en,
                    notes_hi=entry.notes_hi,
                    source=entry.source,
                    reviewed=entry.reviewed,
                )
        elif token in by_id:
            entry = by_id[token]
            matched_classes.add(entry.frost_class)
            threshold = float(config.crop_thresholds_c[entry.frost_class])
            hits = _count_exposed_nights(nights, threshold)
            exposed_entries[entry.id] = ExposedCropSuggestion(
                id=entry.id,
                name_en=entry.name_en,
                name_hi=entry.name_hi,
                frost_class=entry.frost_class,
                nights_at_or_below_threshold=hits,
                threshold_c=threshold,
                notes_en=entry.notes_en,
                notes_hi=entry.notes_hi,
                source=entry.source,
                reviewed=entry.reviewed,
            )
        else:
            # E68: friendly generic entry for unknown crop names
            safe_id = f"unknown_{''.join(ch for ch in token if ch.isalnum() or ch == '_')[:24]}"
            label = token.replace("_", " ").title()[:40] or "Unknown crop"
            exposed_entries[safe_id] = ExposedCropSuggestion(
                id=safe_id,
                name_en=f"{label} (unclassified crop)",
                name_hi=f"{label} (अवर्गीकृत फसल)",
                frost_class="unknown",
                nights_at_or_below_threshold=0,
                threshold_c=None,
                notes_en=(
                    "Not listed in the local crop catalog; check frost sensitivity with your KVK."
                ),
                notes_hi="यह फसल स्थानीय सूची में नहीं है; अपने KVK से पाला संवेदनशीलता की पुष्टि करें।",
                source="unreviewed",
                reviewed=False,
            )

    def _exposed_sort_key(item: ExposedCropSuggestion) -> tuple[int, int, str]:
        rank = (
            _CLASS_RANK[item.frost_class]
            if isinstance(item.frost_class, CropClass)
            else 9
        )
        return (-item.nights_at_or_below_threshold, rank, item.id)

    exposed_sorted = sorted(exposed_entries.values(), key=_exposed_sort_key)

    # Hardier options from crops.json strictly hardier than the household's least-hardy class.
    if matched_classes:
        min_rank = min(_CLASS_RANK[c] for c in matched_classes)
        target_classes = [c for c, r in _CLASS_RANK.items() if r > min_rank]
    else:
        target_classes = [CropClass.HARDY, CropClass.MODERATE]

    consider_candidates = [
        entry
        for entry in cat.crops
        if entry.frost_class in target_classes and entry.id not in exposed_entries
    ]
    consider_candidates.sort(key=lambda e: (-_CLASS_RANK[e.frost_class], e.id))

    consider = [
        ConsiderCropSuggestion(
            id=e.id,
            name_en=e.name_en,
            name_hi=e.name_hi,
            frost_class=e.frost_class,
            threshold_c=float(config.crop_thresholds_c[e.frost_class]),
            notes_en=e.notes_en,
            notes_hi=e.notes_hi,
            source=e.source,
            reviewed=e.reviewed,
        )
        for e in consider_candidates
    ]

    basis = (
        f"{len(nights)} nights (model weather data, recomputed with the same rules, "
        "not sensor readings)"
        if nights
        else "0 nights (no recent forecast history available yet)"
    )

    return CropSuggestionsResponse(
        exposed=exposed_sorted,
        consider=consider,
        basis=basis,
        disclaimer=SUGGESTIONS_DISCLAIMER,
    )


_CLASS_MAP: dict[str, CropClass] = {c.value: c for c in CropClass}
