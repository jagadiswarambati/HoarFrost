"""Unit tests for the replay weather adapter (E7)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from hoarfrost.adapters.replay import ReplayProvider, list_replay_scenarios
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.errors import NotFound
from hoarfrost.domain.models import CropClass, RiskLevel
from hoarfrost.domain.risk import assess_night

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_loads_valid_replay_fixture_and_returns_replay_source() -> None:
    provider = ReplayProvider(scenario_id="sample_cold", fixtures_dir=FIXTURES)
    result = provider.get_window(28.3, 74.96, date(2026, 12, 20))
    assert result.source == "replay"
    assert result.label
    assert len(result.points) == 9
    assessment = assess_night(
        result.points,
        anchor_date=date(2026, 12, 20),
        crops=[CropClass.SENSITIVE],
        config=load_thresholds(),
    )
    assert assessment.level == RiskLevel.HIGH


def test_list_replay_scenarios_finds_fixture() -> None:
    scenarios = list_replay_scenarios(FIXTURES)
    ids = [m.id for m in scenarios]
    assert "sample_cold" in ids


def test_missing_or_path_traversal_fixture_raises_not_found(tmp_path: Path) -> None:
    with pytest.raises(NotFound):
        ReplayProvider(scenario_id="does_not_exist", fixtures_dir=tmp_path).get_window(
            28.3, 74.96, date(2026, 12, 20)
        )
    with pytest.raises(NotFound):
        ReplayProvider(scenario_id="../secret", fixtures_dir=tmp_path).get_window(
            28.3, 74.96, date(2026, 12, 20)
        )


def test_invalid_replay_fixture_raises_not_found(tmp_path: Path) -> None:
    bad_json = tmp_path / "replay_broken.json"
    bad_json.write_text("{not json", encoding="utf-8")
    with pytest.raises(NotFound):
        ReplayProvider(scenario_id="broken", fixtures_dir=tmp_path).get_window(
            28.3, 74.96, date(2026, 12, 20)
        )

    bad_schema = tmp_path / "replay_badunit.json"
    data = json.loads((FIXTURES / "replay_sample_cold.json").read_text(encoding="utf-8"))
    data["hourly_units"]["wind_speed_10m"] = "km/h"
    bad_schema.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(NotFound):
        ReplayProvider(scenario_id="badunit", fixtures_dir=tmp_path).get_window(
            28.3, 74.96, date(2026, 12, 20)
        )
