"""Replay fixture loader adapter (E7). Never falls through to live weather."""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from hoarfrost.adapters.open_meteo import parse_open_meteo_hourly
from hoarfrost.domain.errors import NotFound
from hoarfrost.domain.timeutil import ensure_aware
from hoarfrost.ports.weather import WeatherResult


def _resolve_default_fixtures_dir() -> Path:
    repo_fixtures = Path(__file__).resolve().parents[3] / "tests" / "fixtures"
    if repo_fixtures.is_dir():
        return repo_fixtures
    return Path(__file__).resolve().parents[2] / "fixtures"


DEFAULT_FIXTURES_DIR = _resolve_default_fixtures_dir()
_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")


class ReplayMetadata(BaseModel):
    """Metadata recorded alongside a replay night fixture."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    label: str
    location: str
    lat: float
    lon: float
    night_date: date
    source_url: str
    fetched_at: datetime

    @field_validator("fetched_at")
    @classmethod
    def _aware_fetched_at(cls, value: datetime) -> datetime:
        return ensure_aware(value)


def _load_fixture(scenario_id: str, fixtures_dir: Path) -> tuple[ReplayMetadata, dict[str, object]]:
    if not _SAFE_ID_RE.match(scenario_id):
        raise NotFound(f"Invalid replay scenario id: {scenario_id!r}")
    path = (fixtures_dir / f"replay_{scenario_id}.json").resolve()
    if path.parent != fixtures_dir.resolve() or not path.is_file():
        raise NotFound(f"Replay fixture not found: {scenario_id!r}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or "metadata" not in raw:
            raise ValueError("Missing 'metadata' block")
        metadata = ReplayMetadata.model_validate(raw["metadata"])
        return metadata, raw
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise NotFound(f"Invalid replay fixture {scenario_id!r}: {exc}") from exc


def load_replay_metadata(scenario_id: str, fixtures_dir: Path | None = None) -> ReplayMetadata:
    """Load and validate metadata for one replay scenario; raises NotFound if missing/invalid."""
    target = fixtures_dir if fixtures_dir is not None else DEFAULT_FIXTURES_DIR
    metadata, _ = _load_fixture(scenario_id, target)
    return metadata


def list_replay_scenarios(fixtures_dir: Path | None = None) -> list[ReplayMetadata]:
    """Return metadata for every valid ``replay_*.json`` fixture in ``fixtures_dir``."""
    target = fixtures_dir if fixtures_dir is not None else DEFAULT_FIXTURES_DIR
    if not target.is_dir():
        return []
    items: list[ReplayMetadata] = []
    for path in sorted(target.glob("replay_*.json")):
        scenario_id = path.stem.removeprefix("replay_")
        try:
            metadata, _ = _load_fixture(scenario_id, target)
            items.append(metadata)
        except NotFound:
            continue
    return items


class ReplayProvider:
    """WeatherProvider backed solely by a validated local replay JSON fixture."""

    def __init__(self, scenario_id: str, fixtures_dir: Path | None = None) -> None:
        self._scenario_id = scenario_id
        self._fixtures_dir = fixtures_dir if fixtures_dir is not None else DEFAULT_FIXTURES_DIR

    def get_window(self, lat: float, lon: float, anchor_date: date) -> WeatherResult:
        """Load and validate the configured replay fixture; raises NotFound on any error."""
        _ = (lat, lon, anchor_date)
        metadata, raw = _load_fixture(self._scenario_id, self._fixtures_dir)
        try:
            points = parse_open_meteo_hourly(raw)
        except (ValidationError, ValueError) as exc:
            raise NotFound(f"Invalid hourly data in replay {self._scenario_id!r}: {exc}") from exc
        return WeatherResult(
            points=points,
            source="replay",
            fetched_at=metadata.fetched_at,
            label=metadata.label,
        )
