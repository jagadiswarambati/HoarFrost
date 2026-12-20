"""Clock port protocol for injectable timezone-aware current time."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Provides the current instant as a timezone-aware datetime."""

    def now(self) -> datetime:
        """Return the current timezone-aware datetime."""
        ...
