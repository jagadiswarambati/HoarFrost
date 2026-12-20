"""Pydantic loader and validator for backend/config/thresholds.json."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hoarfrost.domain.models import CropClass


def _resolve_thresholds_path() -> Path:
    candidates = (
        Path(__file__).resolve().parents[3] / "config" / "thresholds.json",
        Path(__file__).resolve().parents[2] / "config" / "thresholds.json",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


DEFAULT_THRESHOLDS_PATH = _resolve_thresholds_path()


class ThresholdsConfig(BaseModel):
    """Validated heuristic risk-engine parameters.

    Units: temperatures/offsets in °C, wind scale in m/s, hours as integer count.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    params_version: str = Field(min_length=1)
    reviewed: bool
    source: str = Field(min_length=1)
    crop_thresholds_c: dict[CropClass, float]
    rad_coeff_a_c: float = Field(ge=0.0, allow_inf_nan=False)
    wind_scale_b_ms: float = Field(gt=0.0, allow_inf_nan=False)
    watch_margin_c: float = Field(ge=0.0, allow_inf_nan=False)
    uncertainty_band_c: float = Field(ge=0.0, allow_inf_nan=False)
    warm_night_offset_c: float = Field(ge=0.0, allow_inf_nan=False)
    min_usable_hours: int = Field(ge=1, le=9)
    low_lying_adjust_c: float = Field(ge=0.0, le=2.0, allow_inf_nan=False)
    calf_trigger_c: float = Field(ge=-60.0, le=60.0, allow_inf_nan=False)
    heater_trigger_c: float = Field(ge=-60.0, le=60.0, allow_inf_nan=False)

    @model_validator(mode="after")
    def _require_all_crop_classes(self) -> ThresholdsConfig:
        missing = [crop.value for crop in CropClass if crop not in self.crop_thresholds_c]
        if missing:
            raise ValueError(f"Missing crop_thresholds_c entries: {', '.join(missing)}")
        return self


def load_thresholds(path: Path | None = None) -> ThresholdsConfig:
    """Load and validate thresholds.json, failing loudly on missing or invalid data."""
    target = path if path is not None else DEFAULT_THRESHOLDS_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return ThresholdsConfig.model_validate(raw)
