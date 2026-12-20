"""English transcript copy templates (paired with every Hindi call, RULES.md X-1)."""

from __future__ import annotations

from hoarfrost.domain.models import CropClass

DEFAULT_NAME_EN = "Farmer"
TIME_WINDOW_EN = "10 PM to 7 AM IST"
RECHECK_10PM_EN = "Forecast is close to the threshold; please re-check at 10 PM."

CROP_LABELS_EN: dict[CropClass, str] = {
    CropClass.SENSITIVE: "sensitive crop",
    CropClass.MODERATE: "moderate crop",
    CropClass.HARDY: "hardy crop",
}

GENERAL_CROP_EN = "crop"

CALL_HIGH_EN = (
    "{name}, frost risk is HIGH for your {crop} from {window}; estimated ground temperature is "
    "about {temp} C."
)
CALL_WATCH_EN = (
    "{name}, frost risk is WATCH for your {crop} from {window}; estimated ground temperature is "
    "about {temp} C."
)
CALL_LOW_COOL_EN = (
    "{name}, frost risk is LOW for your {crop} from {window}; estimated ground temperature is "
    "about {temp} C."
)
CALL_WARM_EN = "{name}, there is no cold risk tonight."
CALL_INSUFFICIENT_EN = (
    "{name}, there is not enough weather data tonight, so no frost advice is given."
)
