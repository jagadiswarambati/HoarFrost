"""Live Open-Meteo contract test (marked network; skipped in CI)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hoarfrost.adapters.open_meteo import OpenMeteoProvider
from hoarfrost.domain.timeutil import night_anchor_date


class _UtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


@pytest.mark.network
def test_open_meteo_live_contract() -> None:
    clock = _UtcClock()
    provider = OpenMeteoProvider(clock=clock)
    anchor = night_anchor_date(clock.now())
    res = provider.get_window(28.3, 74.96, anchor)
    assert res.source == "live"
    assert len(res.points) >= 24
