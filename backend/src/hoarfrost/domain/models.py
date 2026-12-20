"""Pure Pydantic v2 domain models for the heuristic frost risk engine."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RiskLevel(StrEnum):
    """Frost risk level returned by the rule-based heuristic."""

    HIGH = "HIGH"
    WATCH = "WATCH"
    LOW = "LOW"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class CropClass(StrEnum):
    """Crop frost-sensitivity class."""

    SENSITIVE = "sensitive"
    MODERATE = "moderate"
    HARDY = "hardy"


class FieldPosition(StrEnum):
    """Micro-site terrain position affecting cold-air pooling."""

    FLAT = "flat"
    LOW_LYING = "low_lying"


class HourlyPoint(BaseModel):
    """Single hourly forecast observation for the night window.

    Units: temperatures in °C, cloud cover in %, wind speed in m/s, time timezone-aware.
    Any field except ``time`` may be ``None`` when upstream data is missing.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    time: datetime
    temp_2m_c: float | None = Field(default=None, ge=-60.0, le=60.0, allow_inf_nan=False)
    dew_point_c: float | None = Field(default=None, ge=-60.0, le=60.0, allow_inf_nan=False)
    cloud_cover_pct: float | None = Field(default=None, ge=0.0, le=100.0, allow_inf_nan=False)
    wind_ms: float | None = Field(default=None, ge=0.0, le=60.0, allow_inf_nan=False)
    soil_temp_c: float | None = Field(default=None, ge=-60.0, le=60.0, allow_inf_nan=False)

    @field_validator("time")
    @classmethod
    def _require_aware_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("HourlyPoint.time must be timezone-aware")
        return value


class CropAssessment(BaseModel):
    """Per-crop heuristic assessment result (temperatures in °C)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    crop: CropClass
    threshold_c: float
    level: RiskLevel
    margin_c: float | None
    uncertain: bool
    visible_frost_likely: bool


class Assessment(BaseModel):
    """Overall heuristic night frost risk assessment.

    Units: temperatures in °C, cloud cover in %, wind speed in m/s, window bounds in IST.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    level: RiskLevel
    worst_hour: datetime | None
    t_ground_c: float | None
    t_2m_c: float | None
    cloud_pct: float | None
    wind_ms: float | None
    dew_point_c: float | None
    threshold_c: float | None
    margin_c: float | None
    uncertain: bool
    visible_frost_likely: bool
    cold_risk: bool
    frost_module_active: bool
    usable_hours: int
    window_start: datetime
    window_end: datetime
    per_crop: tuple[CropAssessment, ...]
    inputs: tuple[HourlyPoint, ...]
    rules_version: str
    params_version: str
