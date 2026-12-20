"""Hindi spoken temperature formatting without minus or degree symbols (E11)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def round_temp_for_speech(temp_c: float) -> int:
    """Round a temperature in °C to the nearest whole degree (half away from zero)."""
    return int(Decimal(str(temp_c)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_temp_hi(temp_c: float) -> str:
    """Render a temperature in °C for Hindi speech (no hyphen, minus sign, or degree sign)."""
    rounded = round_temp_for_speech(temp_c)
    if rounded < 0:
        return f"शून्य से {abs(rounded)} डिग्री नीचे"
    if rounded == 0:
        return "शून्य डिग्री"
    return f"{rounded} डिग्री"
