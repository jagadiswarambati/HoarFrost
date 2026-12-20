"""Unit tests for spoken Hindi temperature rendering (E11)."""

from __future__ import annotations

import pytest
from hoarfrost.domain.numbers_hi import format_temp_hi, round_temp_for_speech


@pytest.mark.parametrize(
    ("temp_c", "expected_int", "expected_hi"),
    [
        (-3.4, -3, "शून्य से 3 डिग्री नीचे"),
        (-0.5, -1, "शून्य से 1 डिग्री नीचे"),
        (0.0, 0, "शून्य डिग्री"),
        (0.4, 0, "शून्य डिग्री"),
        (1.5, 2, "2 डिग्री"),
        (12.0, 12, "12 डिग्री"),
    ],
)
def test_format_temp_hi_examples(temp_c: float, expected_int: int, expected_hi: str) -> None:
    assert round_temp_for_speech(temp_c) == expected_int
    rendered = format_temp_hi(temp_c)
    assert rendered == expected_hi
    assert "-" not in rendered
    assert "\u2212" not in rendered
    assert "\u00b0" not in rendered
