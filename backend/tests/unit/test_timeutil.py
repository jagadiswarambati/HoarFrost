"""Unit tests for time semantics in Asia/Kolkata (E1, E2)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from hoarfrost.domain.timeutil import (
    IST,
    ensure_aware,
    in_night_window,
    night_anchor_date,
    night_anchor_from_clock,
    night_window,
    to_ist,
)


class _FakeClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


@pytest.mark.parametrize(
    ("dt_ist", "expected_anchor"),
    [
        (datetime(2026, 12, 20, 0, 0, tzinfo=IST), date(2026, 12, 19)),
        (datetime(2026, 12, 20, 2, 0, tzinfo=IST), date(2026, 12, 19)),
        (datetime(2026, 12, 20, 6, 59, 59, tzinfo=IST), date(2026, 12, 19)),
        (datetime(2026, 12, 20, 7, 0, 0, tzinfo=IST), date(2026, 12, 20)),
        (datetime(2026, 12, 20, 12, 0, tzinfo=IST), date(2026, 12, 20)),
        (datetime(2026, 12, 20, 16, 0, tzinfo=IST), date(2026, 12, 20)),
        (datetime(2026, 12, 20, 20, 0, tzinfo=IST), date(2026, 12, 20)),
        # Month boundary (E1)
        (datetime(2027, 1, 1, 2, 30, tzinfo=IST), date(2026, 12, 31)),
        (datetime(2027, 1, 1, 6, 59, tzinfo=IST), date(2026, 12, 31)),
        (datetime(2027, 1, 1, 7, 0, tzinfo=IST), date(2027, 1, 1)),
    ],
)
def test_night_anchor_date_table(dt_ist: datetime, expected_anchor: date) -> None:
    assert night_anchor_date(dt_ist) == expected_anchor
    assert night_anchor_from_clock(_FakeClock(dt_ist)) == expected_anchor


def test_night_anchor_converts_from_utc() -> None:
    # 2026-12-20 01:29 UTC == 2026-12-20 06:59 IST -> anchor Dec 19
    assert night_anchor_date(datetime(2026, 12, 20, 1, 29, tzinfo=UTC)) == date(2026, 12, 19)
    # 2026-12-20 01:30 UTC == 2026-12-20 07:00 IST -> anchor Dec 20
    assert night_anchor_date(datetime(2026, 12, 20, 1, 30, tzinfo=UTC)) == date(2026, 12, 20)


def test_naive_datetime_rejected() -> None:
    naive = datetime(2026, 12, 20, 16, 0)
    with pytest.raises(ValueError, match="timezone-aware"):
        ensure_aware(naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        to_ist(naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        night_anchor_date(naive)
    start, end = night_window(date(2026, 12, 20))
    with pytest.raises(ValueError, match="timezone-aware"):
        in_night_window(naive, start, end)


def test_night_window_crosses_midnight_in_ist() -> None:
    start, end = night_window(date(2026, 12, 31))
    assert start == datetime(2026, 12, 31, 22, 0, tzinfo=IST)
    assert end == datetime(2027, 1, 1, 7, 0, tzinfo=IST)
    assert end - start == timedelta(hours=9)
    assert start.tzinfo is not None and end.tzinfo is not None
    assert in_night_window(datetime(2026, 12, 31, 22, 0, tzinfo=IST), start, end)
    assert in_night_window(datetime(2027, 1, 1, 6, 0, tzinfo=IST), start, end)
    assert not in_night_window(datetime(2026, 12, 31, 21, 59, tzinfo=IST), start, end)
    assert not in_night_window(datetime(2027, 1, 1, 7, 0, tzinfo=IST), start, end)
    # UTC equivalent of 23:00 IST on Dec 31 is 17:30 UTC on Dec 31
    assert in_night_window(datetime(2026, 12, 31, 17, 30, tzinfo=UTC), start, end)
