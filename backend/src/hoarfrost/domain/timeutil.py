"""Pure Asia/Kolkata night-anchoring and window utilities (E1, E2)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from hoarfrost.ports.clock import Clock

IST = ZoneInfo("Asia/Kolkata")
ANCHOR_CUTOFF_HOUR_IST = 7
WINDOW_START_HOUR_IST = 22
WINDOW_END_HOUR_IST = 7


def ensure_aware(dt: datetime) -> datetime:
    """Validate that a datetime is timezone-aware and return it unchanged."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return dt


def to_ist(dt: datetime) -> datetime:
    """Convert a timezone-aware datetime to Asia/Kolkata (IST)."""
    return ensure_aware(dt).astimezone(IST)


def night_anchor_date(now: datetime) -> date:
    """Return the anchor date for "tonight" given a timezone-aware instant.

    Before 07:00 IST, the anchor date is yesterday; at or after 07:00 IST, it is today.
    """
    now_ist = to_ist(now)
    if now_ist.hour < ANCHOR_CUTOFF_HOUR_IST:
        return now_ist.date() - timedelta(days=1)
    return now_ist.date()


def night_anchor_from_clock(clock: Clock) -> date:
    """Return tonight's anchor date using an injected Clock port."""
    return night_anchor_date(clock.now())


def night_window(anchor: date) -> tuple[datetime, datetime]:
    """Return ``(start, end)`` of the 9-hour night window in IST.

    Window spans ``anchor`` 22:00 IST through ``anchor + 1 day`` 07:00 IST (half-open).
    """
    start = datetime.combine(anchor, time(WINDOW_START_HOUR_IST, 0), tzinfo=IST)
    end = datetime.combine(anchor + timedelta(days=1), time(WINDOW_END_HOUR_IST, 0), tzinfo=IST)
    return start, end


def in_night_window(dt: datetime, window_start: datetime, window_end: datetime) -> bool:
    """Return True if a timezone-aware datetime falls inside ``[window_start, window_end)``."""
    dt_ist = to_ist(dt)
    start_ist = to_ist(window_start)
    end_ist = to_ist(window_end)
    return start_ist <= dt_ist < end_ist
