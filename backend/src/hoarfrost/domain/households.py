"""Household profile domain models, validation (E8, E13, E15), and log-safe hashing (E20)."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from hoarfrost.domain.models import CropClass, FieldPosition

LAT_MIN = 6.0
LAT_MAX = 38.0
LON_MIN = 68.0
LON_MAX = 98.0
GROUP_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
MAX_BODY_BYTES = 262_144  # 256 KB (RULES.md S-6)

DAILY_CAPS: dict[str, int] = {
    "calls": 50,
    "questions": 30,
    "history": 60,
    "suggestions": 60,
    "analytics": 30,
}


class AnimalType(StrEnum):
    """Supported household livestock enum values (docs/contracts.md)."""

    NONE = "none"
    CALF = "calf"
    CATTLE = "cattle"
    BUFFALO = "buffalo"
    GOAT = "goat"


class HeaterType(StrEnum):
    """Supported household heater enum values (docs/contracts.md)."""

    NONE = "none"
    CHARCOAL = "charcoal"
    COAL = "coal"
    WOOD = "wood"
    ELECTRIC = "electric"
    GAS = "gas"


def hash_household_ref(household_id: str) -> str:
    """Return a short non-reversible SHA-256 reference for structured logging (E20)."""
    return hashlib.sha256(household_id.encode("utf-8")).hexdigest()[:12]


def parse_household_id(raw_id: str) -> str:
    """Validate that ``raw_id`` is a canonical UUID4 string; raises ValueError otherwise."""
    parsed = UUID(raw_id)
    if parsed.version != 4:
        raise ValueError("household_id must be a UUID4")
    return str(parsed)


def _validate_first_name(value: str) -> str:
    # Strip control chars first (E13), then trim and collapse internal spaces.
    without_ctrl = "".join(ch for ch in value if unicodedata.category(ch)[0] != "C")
    cleaned = re.sub(r"\s+", " ", without_ctrl).strip()
    if not cleaned:
        raise ValueError("first_name must not be empty")
    if len(cleaned) > 40:
        raise ValueError("first_name must be at most 40 characters")
    if any(ch in {"<", ">", "&"} for ch in cleaned):
        raise ValueError("first_name must not contain HTML markup characters")
    # Reject emoji / symbol pictographs at API boundary (S2 smoke test expects 400).
    for ch in cleaned:
        cat = unicodedata.category(ch)
        if cat[0] == "S":
            raise ValueError("first_name must contain plain text only (no emoji or symbols)")
    return cleaned


class HouseholdCreateRequest(BaseModel):
    """Validated POST /households input payload (RULES.md S-6, S-8, E8, E13)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    first_name: str
    language: str = Field(default="hi-IN", pattern=r"^hi-IN$")
    lat: float = Field(ge=LAT_MIN, le=LAT_MAX, allow_inf_nan=False)
    lon: float = Field(ge=LON_MIN, le=LON_MAX, allow_inf_nan=False)
    crops: tuple[CropClass, ...] = Field(default=(), max_length=5)
    animals: tuple[AnimalType, ...] = Field(default=())
    heater_type: HeaterType = HeaterType.NONE
    field_position: FieldPosition = FieldPosition.FLAT
    group: str | None = None

    @field_validator("first_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return _validate_first_name(value)

    @field_validator("lat", "lon")
    @classmethod
    def _round_coords(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("group")
    @classmethod
    def _validate_group(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not GROUP_SLUG_RE.match(value):
            raise ValueError("group must be a lowercase slug (1-32 chars)")
        return value


class HouseholdProfile(BaseModel):
    """Persisted household record (data-minimised, no phone/exact address, 14-day TTL)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    household_id: str
    first_name: str
    language: str
    lat_rounded: float = Field(ge=LAT_MIN, le=LAT_MAX, allow_inf_nan=False)
    lon_rounded: float = Field(ge=LON_MIN, le=LON_MAX, allow_inf_nan=False)
    crops: tuple[CropClass, ...]
    animals: tuple[AnimalType, ...]
    heater_type: HeaterType
    field_position: FieldPosition
    group: str | None = None
    created_at: datetime
    ttl: int
